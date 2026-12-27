"""Import the original aid list from the Excel workbook (read-only).

Rules (docs/PRD.md section 7.6):
- A main-sheet row is rejected only for an empty/invalid/duplicated head ID,
  or an empty/invalid mobile_1 after normalisation.
- Every other field is imported as-is; unknown lookup values become null with a warning.
- Sub-sheet rows are linked to their family by the head ID.
- Families that already exist are skipped (idempotent).
- Everything is written to logs/import_<YYYYMMDD_HHMMSS>.log.
"""

import re
from datetime import date, datetime
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from beneficiaries.models import (
    Family,
    FamilyMember,
    Gender,
    HousingStatus,
    InjuryType,
    MaritalStatus,
    SpecialCaseType,
)

MAIN_SHEET = "الاساسي"

# Columns of the main sheet -> internal keys.
MAIN_COLUMNS = {
    "head_id": "الهوية",
    "head_name": "الاسم",
    "mobile_1": "الجوال",
    "mobile_2": "جوال_2",
    "gender": "الجنس",
    "marital_status": "الحالة_الاجتماعية",
    "family_size": "عدد_الافراد",
    "spouse_id": "هوية_الزوج",
    "spouse_name": "اسم_الزوج",
    "housing_status": "وضع_السكن",
}
MAIN_REQUIRED = ("head_id", "mobile_1")

# Sub-sheets: name -> (columns, member flag, date field).
SUB_SHEETS = {
    "الايتام": {
        "columns": {
            "name": "اسم_اليتيم",
            "id": "هوية_اليتيم",
            "date": "تاريخ الميلاد",
            "head_id": "هوية_ولي_الامر",
        },
        "flag": "is_orphan",
        "date_field": "birth_date",
    },
    "اطفال": {
        "columns": {
            "name": "اسم_الطفل",
            "id": "هوية_الطفل",
            "date": "تاريخ_الميلاد",
            "head_id": "هوية_رب_الاسرة",
        },
        "flag": "is_child",
        "date_field": "birth_date",
    },
    "الجرحى": {
        "columns": {
            "name": "اسم_الجريح",
            "id": "هوية_الجريح",
            "date": "تاريخ_الاصابة",
            "head_id": "هوية_رب_الاسرة",
            "notes": "ملاحظات",
        },
        "flag": "is_injured",
        "date_field": "injury_date",
        "notes_field": "injury_notes",
    },
    "الشهداء": {
        "columns": {
            "name": "اسم_الشهيد",
            "id": "هوية_الشهيد",
            "date": "تاريخ_الاستشهاد",
            "head_id": "هوية_رب_الاسرة",
        },
        "flag": "is_martyr",
        "date_field": "martyrdom_date",
    },
    "الحالات_الخاصة": {
        "columns": {
            "name": "الاسم",
            "id": "الهوية",
            "type": "نوع_الحالة",
            "head_id": "هوية_رب_الاسرة",
            "notes": "ملاحظات",
        },
        "flag": "is_special_case",
        "notes_field": "special_case_notes",
        "type_field": "special_case_type",
        "type_model": SpecialCaseType,
    },
}

# A member flag -> the matching fields on Family when the person is the head or the spouse.
HEAD_FLAGS = {
    "is_injured": ("head_is_injured", "head_injury_date", "head_injury_notes"),
    "is_special_case": ("head_is_special_case", None, "head_special_case_notes"),
}
SPOUSE_FLAGS = {
    "is_injured": ("spouse_is_injured", "spouse_injury_date", "spouse_injury_notes"),
    "is_martyr": ("spouse_is_martyr", "spouse_martyrdom_date", None),
    "is_special_case": ("spouse_is_special_case", None, "spouse_special_case_notes"),
}
TYPE_FIELDS = {"head": "head_special_case_type", "spouse": "spouse_special_case_type"}

NATIONAL_ID_RE = re.compile(r"^[0-9]{9}$")
MOBILE_RE = re.compile(r"^05[0-9]{8}$")
# Invisible direction marks that Excel/phones sometimes paste around numbers.
INVISIBLE_RE = re.compile("[\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00a0\\s]")
DATE_FORMATS = ("%d/%m/%Y", "%Y/%m/%d", "%Y-%m-%d", "%d-%m-%Y", "%d.%m.%Y")


def _is_empty(value):
    return value is None or (isinstance(value, str) and value.strip() == "")


def _clean_text(value):
    if _is_empty(value):
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r"\s+", " ", str(value)).strip()


def _clean_digits(value):
    """Return a digit string from a number or text cell (e.g. 591234567.0 -> '591234567')."""
    if _is_empty(value):
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return INVISIBLE_RE.sub("", str(value))


def normalize_mobile(value):
    """Add the leading 0 that Excel drops from numeric mobiles (5xxxxxxxx -> 05xxxxxxxx)."""
    digits = _clean_digits(value)
    if re.fullmatch(r"5[0-9]{8}", digits):
        digits = "0" + digits
    return digits


def normalize_arabic(text):
    """Normalise hamza forms and spaces for lookup matching only."""
    text = re.sub("[أإآ]", "ا", _clean_text(text))
    return re.sub(r"\s+", " ", text).strip()


def parse_date(value):
    """Return (date or None, ok). ok is False when a non-empty value could not be read."""
    if _is_empty(value):
        return None, True
    if isinstance(value, datetime):
        return value.date(), True
    if isinstance(value, date):
        return value, True
    text = str(value).strip().replace("\\", "/")
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date(), True
        except ValueError:
            continue
    return None, False


class ImportLog:
    def __init__(self):
        self.lines = []
        self.rejected = 0
        self.warnings = 0
        self.skipped = 0

    def _add(self, kind, sheet, row, reason):
        self.lines.append(f"[{kind}] الشيت: {sheet} | الصف: {row} | {reason}")

    def reject(self, sheet, row, reason):
        self.rejected += 1
        self._add("مرفوض", sheet, row, reason)

    def skip(self, sheet, row, reason):
        self.skipped += 1
        self._add("متخطى", sheet, row, reason)

    def note(self, sheet, row, reason):
        self._add("ملاحظة", sheet, row, reason)

    def warn(self, sheet, row, reason):
        self.warnings += 1
        self._add("تحذير", sheet, row, reason)


class Command(BaseCommand):
    help = "استيراد كشف الإغاثة من ملف الإكسل (للقراءة فقط) مع ملف log للأخطاء."

    def add_arguments(self, parser):
        parser.add_argument("path", help="مسار ملف الإكسل (.xlsx)")
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="تنفيذ كل الفحوصات وكتابة الـ log دون حفظ أي شيء في قاعدة البيانات.",
        )
        parser.add_argument(
            "--log-dir",
            default=None,
            help="مجلد ملف الـ log (الافتراضي: logs/ في جذر المشروع).",
        )

    def handle(self, *args, **options):
        path = Path(options["path"])
        dry_run = options["dry_run"]
        workbook = self._open_workbook(path)
        try:
            log = ImportLog()
            self.lookups = self._load_lookups()
            with transaction.atomic():
                stats = self._import(workbook, log)
                if dry_run:
                    transaction.set_rollback(True)
        finally:
            workbook.close()

        log_path = self._write_log(options["log_dir"], path, dry_run, stats, log)
        mode = "تجربة (--dry-run): لم يُحفظ أي شيء" if dry_run else "استيراد فعلي"
        self.stdout.write(
            f"{mode}\n"
            f"الأسر المستوردة: {stats['families']}\n"
            f"الأفراد المستوردون: {stats['members']}\n"
            f"تحديثات على رب الأسرة/الزوج: {stats['family_flags']}\n"
            f"الصفوف المرفوضة: {log.rejected}\n"
            f"الصفوف المتخطاة: {log.skipped}\n"
            f"التحذيرات: {log.warnings}\n"
            f"ملف الـ log: {log_path}"
        )

    # ------------------------------------------------------------------ setup
    def _open_workbook(self, path):
        if not path.is_file():
            raise CommandError(f"الملف غير موجود: {path}")
        try:
            import openpyxl

            # Read-only: the source file is never modified or saved.
            return openpyxl.load_workbook(path, read_only=True, data_only=True)
        except Exception as exc:  # openpyxl raises several types for bad files
            raise CommandError(f"تعذر فتح الملف كملف إكسل صالح: {path} ({exc})") from exc

    def _load_lookups(self):
        lookups = {}
        for model in (Gender, MaritalStatus, HousingStatus, InjuryType, SpecialCaseType):
            lookups[model] = {
                normalize_arabic(obj.name_ar): obj for obj in model.objects.all()
            }
        return lookups

    def _lookup(self, model, value, label, sheet, row, log):
        text = _clean_text(value)
        if not text:
            return None
        obj = self.lookups[model].get(normalize_arabic(text))
        if obj is None:
            log.warn(sheet, row, f"قيمة {label} «{text}» غير موجودة في القائمة؛ تُركت فارغة.")
        return obj

    def _read_sheet(self, workbook, sheet_name, columns, required=()):
        """Yield (excel_row_number, {key: value}) for rows that have content."""
        ws = workbook[sheet_name]
        rows = ws.iter_rows(values_only=True)
        header = next(rows, None) or ()
        positions = {}
        header_names = [_clean_text(h) for h in header]
        for key, column in columns.items():
            if column in header_names:
                positions[key] = header_names.index(column)
            elif key in required:
                raise CommandError(f"العمود «{column}» غير موجود في شيت «{sheet_name}».")
        for offset, row in enumerate(rows, start=2):
            values = {
                key: (row[pos] if pos < len(row) else None) for key, pos in positions.items()
            }
            if all(_is_empty(v) for v in values.values()):
                continue
            yield offset, values

    # ----------------------------------------------------------------- import
    def _import(self, workbook, log):
        if MAIN_SHEET not in workbook.sheetnames:
            raise CommandError(f"الشيت الأساسي «{MAIN_SHEET}» غير موجود في الملف.")
        stats = {"families": 0, "members": 0, "family_flags": 0}
        present = {n: c for n, c in SUB_SHEETS.items() if n in workbook.sheetnames}
        for sheet_name in SUB_SHEETS:
            if sheet_name not in present:
                log.note(sheet_name, "-", "الشيت غير موجود في الملف؛ تم تخطيه.")
        self.excluded = self._find_excluded_families(workbook, present)
        families = self._import_main(workbook, log, stats)
        for sheet_name, config in present.items():
            self._import_sub_sheet(workbook, sheet_name, config, families, log, stats)
        return stats

    def _find_excluded_families(self, workbook, sub_sheets):
        """Head IDs whose own ID appears in a sub-sheet with no matching head field
        (e.g. the head is listed as a martyr). The user decided to skip the whole family."""
        excluded = {}
        for sheet_name, config in sub_sheets.items():
            if config["flag"] in HEAD_FLAGS:
                continue
            for row_no, values in self._read_sheet(
                workbook, sheet_name, config["columns"], ("id", "head_id")
            ):
                head_id = _clean_digits(values.get("head_id"))
                if head_id and head_id == _clean_digits(values.get("id")):
                    excluded.setdefault(head_id, f"شيت «{sheet_name}» الصف {row_no}")
        return excluded

    def _import_main(self, workbook, log, stats):
        sheet = MAIN_SHEET
        rows = list(self._read_sheet(workbook, sheet, MAIN_COLUMNS, MAIN_REQUIRED))

        id_rows = {}
        for row_no, values in rows:
            head_id = _clean_digits(values.get("head_id"))
            id_rows.setdefault(head_id, []).append(row_no)

        families = {}  # head_id -> Family created in this run
        existing_ids = set(
            Family.objects.filter(head_national_id__in=list(id_rows)).values_list(
                "head_national_id", flat=True
            )
        )

        for row_no, values in rows:
            head_id = _clean_digits(values.get("head_id"))
            if not head_id:
                log.reject(sheet, row_no, "رقم هوية رب الأسرة فارغ.")
                continue
            if not NATIONAL_ID_RE.fullmatch(head_id):
                log.reject(sheet, row_no, f"رقم هوية رب الأسرة «{head_id}» ليس 9 أرقام.")
                continue
            if len(id_rows[head_id]) > 1:
                others = ", ".join(str(r) for r in id_rows[head_id])
                log.reject(
                    sheet, row_no, f"رقم هوية رب الأسرة {head_id} مكرر في الصفوف: {others}."
                )
                continue

            mobile_1 = normalize_mobile(values.get("mobile_1"))
            if not mobile_1:
                log.reject(sheet, row_no, f"رقم الجوال فارغ (الهوية {head_id}).")
                continue
            if not MOBILE_RE.fullmatch(mobile_1):
                log.reject(
                    sheet, row_no, f"رقم الجوال «{mobile_1}» غير صالح (الهوية {head_id})."
                )
                continue

            if head_id in self.excluded:
                log.reject(
                    sheet,
                    row_no,
                    f"رب الأسرة {head_id} مسجل في {self.excluded[head_id]} بهويته نفسها "
                    f"(مثل رب أسرة شهيد)؛ استُبعدت الأسرة كاملة.",
                )
                continue

            if head_id in existing_ids:
                log.skip(sheet, row_no, f"الأسرة {head_id} موجودة مسبقاً؛ لم يُكتب فوقها.")
                continue

            mobile_2 = normalize_mobile(values.get("mobile_2"))
            if mobile_2 and not MOBILE_RE.fullmatch(mobile_2):
                log.warn(
                    sheet, row_no, f"الجوال 2 «{mobile_2}» غير صالح؛ تُرك فارغاً (الهوية {head_id})."
                )
                mobile_2 = ""

            spouse_id = _clean_digits(values.get("spouse_id"))
            if spouse_id and not NATIONAL_ID_RE.fullmatch(spouse_id):
                log.warn(
                    sheet,
                    row_no,
                    f"هوية الزوج/ة «{_clean_text(values.get('spouse_id'))}» ليست 9 أرقام؛ "
                    f"تُركت فارغة (الهوية {head_id}).",
                )
                spouse_id = ""

            family_size = None
            raw_size = values.get("family_size")
            if not _is_empty(raw_size):
                size_text = _clean_digits(raw_size)
                if size_text.isdigit():
                    family_size = int(size_text)
                else:
                    log.warn(
                        sheet, row_no, f"عدد الأفراد «{_clean_text(raw_size)}» ليس رقماً؛ تُرك فارغاً."
                    )

            family = Family.objects.create(
                head_national_id=head_id,
                head_full_name=_clean_text(values.get("head_name")) or None,
                mobile_1=mobile_1,
                mobile_2=mobile_2 or None,
                head_gender=self._lookup(
                    Gender, values.get("gender"), "الجنس", sheet, row_no, log
                ),
                marital_status=self._lookup(
                    MaritalStatus,
                    values.get("marital_status"),
                    "الحالة الاجتماعية",
                    sheet,
                    row_no,
                    log,
                ),
                family_size=family_size,
                spouse_national_id=spouse_id or None,
                spouse_full_name=_clean_text(values.get("spouse_name")),
                housing_status=self._lookup(
                    HousingStatus, values.get("housing_status"), "وضع السكن", sheet, row_no, log
                ),
            )
            families[head_id] = family
            stats["families"] += 1
        return families

    def _import_sub_sheet(self, workbook, sheet, config, families, log, stats):
        columns = config["columns"]
        for row_no, values in self._read_sheet(workbook, sheet, columns, ("id", "head_id")):
            head_id = _clean_digits(values.get("head_id"))
            family = families.get(head_id)
            if family is None:
                if head_id in self.excluded:
                    reason = f"الأسرة {head_id} مستبعدة كاملة (رب الأسرة مسجل بهويته في شيت فرعي)."
                elif Family.objects.filter(head_national_id=head_id).exists():
                    reason = f"الأسرة {head_id} موجودة مسبقاً من استيراد سابق؛ تم تخطي الصف."
                else:
                    reason = f"لا توجد أسرة مستوردة برقم هوية رب الأسرة «{head_id}»."
                log.skip(sheet, row_no, reason)
                continue

            member_id = _clean_digits(values.get("id"))
            if not NATIONAL_ID_RE.fullmatch(member_id):
                log.skip(
                    sheet,
                    row_no,
                    f"رقم هوية الفرد «{member_id}» فارغ أو ليس 9 أرقام (الأسرة {head_id}).",
                )
                continue

            event_date = None
            if "date_field" in config:
                event_date, ok = parse_date(values.get("date"))
                if not ok:
                    log.warn(
                        sheet,
                        row_no,
                        f"التاريخ «{_clean_text(values.get('date'))}» غير مفهوم؛ تُرك فارغاً.",
                    )
            notes = _clean_text(values.get("notes"))
            case_type = None
            if "type_model" in config:
                case_type = self._lookup(
                    config["type_model"], values.get("type"), "نوع الحالة", sheet, row_no, log
                )

            flag = config["flag"]
            if member_id in (family.head_national_id, family.spouse_national_id):
                role = "head" if member_id == family.head_national_id else "spouse"
                mapping = (HEAD_FLAGS if role == "head" else SPOUSE_FLAGS).get(flag)
                if mapping is None:
                    log.skip(
                        sheet,
                        row_no,
                        f"الهوية {member_id} هي هوية {'رب الأسرة' if role == 'head' else 'الزوج/ة'} "
                        f"ولا يوجد لها هذا الحقل في سجل الأسرة {head_id}.",
                    )
                    continue
                flag_field, date_field, notes_field = mapping
                setattr(family, flag_field, True)
                if date_field:
                    setattr(family, date_field, event_date)
                if notes_field:
                    setattr(family, notes_field, notes)
                if case_type is not None:
                    setattr(family, TYPE_FIELDS[role], case_type)
                family.save()
                stats["family_flags"] += 1
                continue

            if FamilyMember.objects.filter(family=family, national_id=member_id).exists():
                log.skip(
                    sheet,
                    row_no,
                    f"الفرد {member_id} مسجل مسبقاً داخل الأسرة {head_id}؛ تم تخطي الصف.",
                )
                continue

            member = FamilyMember(
                family=family,
                national_id=member_id,
                full_name=_clean_text(values.get("name")),
            )
            setattr(member, flag, True)
            if "date_field" in config:
                setattr(member, config["date_field"], event_date)
            if "notes_field" in config:
                setattr(member, config["notes_field"], notes)
            if "type_field" in config:
                setattr(member, config["type_field"], case_type)
            member.save()
            stats["members"] += 1

    # -------------------------------------------------------------------- log
    def _write_log(self, log_dir, source, dry_run, stats, log):
        directory = Path(log_dir) if log_dir else Path(settings.BASE_DIR) / "logs"
        directory.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_path = directory / f"import_{stamp}.log"
        header = [
            f"ملف المصدر: {source}",
            f"الوضع: {'تجربة (--dry-run)' if dry_run else 'استيراد فعلي'}",
            f"الأسر المستوردة: {stats['families']} | الأفراد: {stats['members']} | "
            f"تحديثات رب الأسرة/الزوج: {stats['family_flags']}",
            f"المرفوض: {log.rejected} | المتخطى: {log.skipped} | التحذيرات: {log.warnings}",
            "-" * 60,
        ]
        with open(log_path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("\n".join(header + log.lines) + "\n")
        return log_path
