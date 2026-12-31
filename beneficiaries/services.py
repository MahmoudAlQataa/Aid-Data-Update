from datetime import date
from datetime import timedelta
from types import SimpleNamespace
import uuid

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from .models import (
    Family,
    FamilyMember,
    Gender,
    HousingStatus,
    InjuryType,
    LoginAttempt,
    MaritalStatus,
    SpecialCaseType,
    UpdateRequest,
    UpdateRequestMember,
)
from .validators import (
    validate_child_age,
    validate_mobile_number,
    validate_national_id,
    validate_not_future_date,
)

# Input limits (docs/PRD.md amendment 5, 5.3).
MAX_MEMBER_CARDS = 30
MAX_NAME_LENGTH = 150
MAX_NOTES_LENGTH = 1000


def _check_max_length(value, field_label, max_length, errors):
    if value and len(value) > max_length:
        errors.append(f"{field_label}: يجب ألا يزيد عن {max_length} حرفاً.")


def _parse_date(raw_value, field_label, errors, required=True):
    raw = (raw_value or "").strip()
    if not raw:
        if required:
            errors.append(f"حقل {field_label} إجباري.")
        return None
    try:
        parsed = date.fromisoformat(raw)
    except ValueError:
        errors.append(f"صيغة {field_label} غير صالحة.")
        return None
    try:
        validate_not_future_date(parsed)
    except ValidationError as exc:
        errors.append(f"{field_label}: {exc.message}")
        return parsed
    return parsed


def _parse_active_lookup(model_cls, raw_id, field_label, required, errors):
    raw = (raw_id or "").strip()
    if not raw:
        if required:
            errors.append(f"حقل {field_label} إجباري.")
        return None
    try:
        pk = int(raw)
    except ValueError:
        errors.append(f"قيمة {field_label} غير صالحة.")
        return None
    obj = model_cls.objects.filter(id=pk, is_active=True).first()
    if obj is None:
        errors.append(f"القيمة المختارة في {field_label} غير موجودة أو غير مفعّلة.")
        return None
    return obj


def _parse_member_card(post_data, index, errors, seen_national_ids):
    prefix = f"member_{index}_"
    full_name = post_data.get(f"{prefix}full_name", "").strip()
    national_id = post_data.get(f"{prefix}national_id", "").strip()

    is_orphan = bool(post_data.get(f"{prefix}is_orphan"))
    is_child = bool(post_data.get(f"{prefix}is_child"))
    is_injured = bool(post_data.get(f"{prefix}is_injured"))
    is_special_case = bool(post_data.get(f"{prefix}is_special_case"))
    is_martyr = bool(post_data.get(f"{prefix}is_martyr"))

    label = f"الفرد #{index + 1}"

    if not full_name:
        errors.append(f"{label}: اسم الفرد إجباري.")
    _check_max_length(full_name, f"{label} - اسم الفرد", MAX_NAME_LENGTH, errors)
    gender = _parse_active_lookup(
        Gender,
        post_data.get(f"{prefix}gender"),
        f"{label} - الجنس",
        required=True,
        errors=errors,
    )
    try:
        validate_national_id(national_id)
        if national_id in seen_national_ids:
            errors.append(f"{label}: رقم الهوية {national_id} مكرر داخل نفس الطلب.")
        else:
            seen_national_ids.add(national_id)
    except ValidationError as exc:
        errors.append(f"{label}: {exc.message}")

    has_any_status = any([is_orphan, is_child, is_injured, is_special_case, is_martyr])
    if not has_any_status:
        errors.append(f"{label}: يجب اختيار حالة واحدة على الأقل.")

    if is_martyr and any([is_orphan, is_child, is_injured, is_special_case]):
        errors.append(f"{label}: لا يمكن الجمع بين حالة شهيد وأي حالة أخرى.")

    birth_date = None
    if is_orphan or is_child:
        birth_date = _parse_date(
            post_data.get(f"{prefix}birth_date"), f"{label} - تاريخ الميلاد", errors
        )
        if is_child and birth_date is not None:
            try:
                validate_child_age(birth_date)
            except ValidationError as exc:
                errors.append(f"{label}: {exc.message}")

    injury_date = None
    injury_type = None
    injury_notes = ""
    if is_injured:
        injury_date = _parse_date(
            post_data.get(f"{prefix}injury_date"), f"{label} - تاريخ الإصابة", errors
        )
        injury_type = _parse_active_lookup(
            InjuryType,
            post_data.get(f"{prefix}injury_type"),
            f"{label} - نوع الإصابة",
            required=True,
            errors=errors,
        )
        injury_notes = post_data.get(f"{prefix}injury_notes", "").strip()
        _check_max_length(
            injury_notes, f"{label} - وصف الإصابة", MAX_NOTES_LENGTH, errors
        )

    martyrdom_date = None
    if is_martyr:
        martyrdom_date = _parse_date(
            post_data.get(f"{prefix}martyrdom_date"),
            f"{label} - تاريخ الاستشهاد",
            errors,
        )

    special_case_type = None
    special_case_notes = ""
    if is_special_case:
        special_case_type = _parse_active_lookup(
            SpecialCaseType,
            post_data.get(f"{prefix}special_case_type"),
            f"{label} - نوع الحالة الخاصة",
            required=True,
            errors=errors,
        )
        special_case_notes = post_data.get(f"{prefix}special_case_notes", "").strip()
        _check_max_length(
            special_case_notes, f"{label} - وصف الحالة الخاصة", MAX_NOTES_LENGTH, errors
        )

    cleaned_member = {
        "national_id": national_id,
        "full_name": full_name,
        "gender": gender,
        "is_orphan": is_orphan,
        "is_child": is_child,
        "birth_date": birth_date,
        "is_injured": is_injured,
        "injury_date": injury_date,
        "injury_type": injury_type,
        "injury_notes": injury_notes,
        "is_martyr": is_martyr,
        "martyrdom_date": martyrdom_date,
        "is_special_case": is_special_case,
        "special_case_type": special_case_type,
        "special_case_notes": special_case_notes,
    }
    member_ns = SimpleNamespace(
        **cleaned_member,
        gender_id=gender.id if gender else None,
        injury_type_id=injury_type.id if injury_type else None,
        special_case_type_id=special_case_type.id if special_case_type else None,
    )
    return cleaned_member, member_ns


def _parse_and_validate_family_base(
    post_data, validate_head_nid=False, exclude_family_id=None, strict=True
):
    """Validate base family + head + spouse fields and return (cleaned_data, errors, family_size_raw).

    strict=True (beneficiary /review/): all approved required fields are enforced.
    strict=False (admin dashboard): only head_national_id and mobile_1 are required;
    any other value that is provided must still be valid.
    """
    errors = []

    head_national_id = None
    if validate_head_nid:
        head_national_id = post_data.get("head_national_id", "").strip()
        if not head_national_id:
            errors.append("حقل رقم هوية رب الأسرة إجباري.")
        else:
            try:
                validate_national_id(head_national_id)
            except ValidationError as exc:
                errors.append(f"رقم هوية رب الأسرة: {exc.message}")
            else:
                dup_qs = Family.objects.filter(head_national_id=head_national_id)
                if exclude_family_id is not None:
                    dup_qs = dup_qs.exclude(id=exclude_family_id)
                if dup_qs.exists():
                    errors.append("رقم هوية رب الأسرة مسجل بالفعل لأسرة أخرى.")

    if post_data.get("head_is_martyr"):
        errors.append("خيار شهيد غير مدعوم لرب الأسرة.")

    head_full_name = post_data.get("head_full_name", "").strip()
    if not head_full_name:
        if strict:
            errors.append("حقل اسم رب الأسرة رباعي إجباري.")
        else:
            head_full_name = None
    _check_max_length(head_full_name, "اسم رب الأسرة رباعي", MAX_NAME_LENGTH, errors)

    head_gender = _parse_active_lookup(
        Gender, post_data.get("head_gender"), "الجنس", required=strict, errors=errors
    )
    head_birth_date = _parse_date(
        post_data.get("head_birth_date"),
        "تاريخ ميلاد رب الأسرة",
        errors,
        required=strict,
    )
    marital_status = _parse_active_lookup(
        MaritalStatus,
        post_data.get("marital_status"),
        "الحالة الاجتماعية",
        required=strict,
        errors=errors,
    )
    housing_status = _parse_active_lookup(
        HousingStatus,
        post_data.get("housing_status"),
        "وضع السكن",
        required=strict,
        errors=errors,
    )

    mobile_1 = post_data.get("mobile_1", "").strip()
    if not mobile_1:
        errors.append("حقل رقم الجوال 1 إجباري.")
    else:
        try:
            validate_mobile_number(mobile_1)
        except ValidationError as exc:
            errors.append(f"رقم الجوال 1: {exc.message}")

    mobile_2_raw = post_data.get("mobile_2", "").strip()
    mobile_2 = mobile_2_raw or None
    if mobile_2 is not None:
        try:
            validate_mobile_number(mobile_2)
        except ValidationError as exc:
            errors.append(f"رقم الجوال 2: {exc.message}")

    family_size_raw = post_data.get("family_size", "").strip()
    family_size = None
    if not family_size_raw:
        if strict:
            errors.append("حقل عدد الأفراد إجباري.")
    else:
        try:
            family_size = int(family_size_raw)
            if family_size < 1:
                errors.append("عدد الأفراد يجب أن يكون رقماً صحيحاً موجباً (1 فأكثر).")
        except ValueError:
            errors.append("عدد الأفراد يجب أن يكون رقماً صحيحاً.")

    head_is_injured = bool(post_data.get("head_is_injured"))
    head_injury_date = None
    head_injury_type = None
    head_injury_notes = ""
    if head_is_injured:
        head_injury_date = _parse_date(
            post_data.get("head_injury_date"),
            "تاريخ إصابة رب الأسرة",
            errors,
            required=strict,
        )
        head_injury_type = _parse_active_lookup(
            InjuryType,
            post_data.get("head_injury_type"),
            "نوع إصابة رب الأسرة",
            required=strict,
            errors=errors,
        )
        head_injury_notes = post_data.get("head_injury_notes", "").strip()
        _check_max_length(
            head_injury_notes, "وصف إصابة رب الأسرة", MAX_NOTES_LENGTH, errors
        )

    head_is_special_case = bool(post_data.get("head_is_special_case"))
    head_special_case_type = None
    head_special_case_notes = ""
    if head_is_special_case:
        head_special_case_type = _parse_active_lookup(
            SpecialCaseType,
            post_data.get("head_special_case_type"),
            "نوع الحالة الخاصة لرب الأسرة",
            required=strict,
            errors=errors,
        )
        head_special_case_notes = post_data.get("head_special_case_notes", "").strip()
        _check_max_length(
            head_special_case_notes,
            "وصف الحالة الخاصة لرب الأسرة",
            MAX_NOTES_LENGTH,
            errors,
        )

    # Spouse conditional fields
    marital_code = marital_status.code if marital_status else ""
    hide_spouse = marital_code in ("single", "divorced")

    spouse_national_id = None
    spouse_full_name = ""
    spouse_is_injured = False
    spouse_injury_date = None
    spouse_injury_type = None
    spouse_injury_notes = ""
    spouse_is_martyr = False
    spouse_martyrdom_date = None
    spouse_is_special_case = False
    spouse_special_case_type = None
    spouse_special_case_notes = ""

    if not hide_spouse:
        spouse_nid_raw = post_data.get("spouse_national_id", "").strip()
        spouse_full_name = post_data.get("spouse_full_name", "").strip()
        spouse_required = strict and marital_code in ("married", "widowed")
        if not spouse_nid_raw:
            if spouse_required:
                errors.append("حقل رقم هوية الزوج/الزوجة إجباري.")
        else:
            try:
                validate_national_id(spouse_nid_raw)
            except ValidationError as exc:
                errors.append(f"رقم هوية الزوج/الزوجة: {exc.message}")
        if spouse_required and not spouse_full_name:
            errors.append("حقل اسم الزوج/الزوجة إجباري.")
        _check_max_length(spouse_full_name, "اسم الزوج/الزوجة", MAX_NAME_LENGTH, errors)
        spouse_national_id = spouse_nid_raw or None

        spouse_is_injured = bool(post_data.get("spouse_is_injured"))
        spouse_is_martyr = bool(post_data.get("spouse_is_martyr"))
        spouse_is_special_case = bool(post_data.get("spouse_is_special_case"))

        if spouse_is_martyr and (spouse_is_injured or spouse_is_special_case):
            errors.append(
                "الزوج/الزوجة: لا يمكن الجمع بين حالة شهيد وحالة جريح أو حالة خاصة."
            )

        if spouse_is_injured:
            spouse_injury_date = _parse_date(
                post_data.get("spouse_injury_date"),
                "تاريخ إصابة الزوج/الزوجة",
                errors,
                required=strict,
            )
            spouse_injury_type = _parse_active_lookup(
                InjuryType,
                post_data.get("spouse_injury_type"),
                "نوع إصابة الزوج/الزوجة",
                required=strict,
                errors=errors,
            )
            spouse_injury_notes = post_data.get("spouse_injury_notes", "").strip()
            _check_max_length(
                spouse_injury_notes, "وصف إصابة الزوج/الزوجة", MAX_NOTES_LENGTH, errors
            )
        if spouse_is_martyr:
            spouse_martyrdom_date = _parse_date(
                post_data.get("spouse_martyrdom_date"),
                "تاريخ استشهاد الزوج/الزوجة",
                errors,
                required=strict,
            )
        if spouse_is_special_case:
            spouse_special_case_type = _parse_active_lookup(
                SpecialCaseType,
                post_data.get("spouse_special_case_type"),
                "نوع الحالة الخاصة للزوج/الزوجة",
                required=strict,
                errors=errors,
            )
            spouse_special_case_notes = post_data.get(
                "spouse_special_case_notes", ""
            ).strip()
            _check_max_length(
                spouse_special_case_notes,
                "وصف الحالة الخاصة للزوج/الزوجة",
                MAX_NOTES_LENGTH,
                errors,
            )

    cleaned_data = {
        "head_full_name": head_full_name,
        "head_gender": head_gender,
        "head_birth_date": head_birth_date,
        "marital_status": marital_status,
        "mobile_1": mobile_1,
        "mobile_2": mobile_2,
        "family_size": family_size,
        "housing_status": housing_status,
        "head_is_injured": head_is_injured,
        "head_injury_date": head_injury_date,
        "head_injury_type": head_injury_type,
        "head_injury_notes": head_injury_notes,
        "head_is_special_case": head_is_special_case,
        "head_special_case_type": head_special_case_type,
        "head_special_case_notes": head_special_case_notes,
        "spouse_national_id": spouse_national_id,
        "spouse_full_name": spouse_full_name,
        "spouse_is_injured": spouse_is_injured,
        "spouse_injury_date": spouse_injury_date,
        "spouse_injury_type": spouse_injury_type,
        "spouse_injury_notes": spouse_injury_notes,
        "spouse_is_martyr": spouse_is_martyr,
        "spouse_martyrdom_date": spouse_martyrdom_date,
        "spouse_is_special_case": spouse_is_special_case,
        "spouse_special_case_type": spouse_special_case_type,
        "spouse_special_case_notes": spouse_special_case_notes,
    }
    if validate_head_nid:
        cleaned_data["head_national_id"] = head_national_id
    return cleaned_data, errors, family_size_raw


def parse_and_validate_admin_family(post_data, family=None):
    """Validate admin create/edit payload for Family and return (cleaned_data, errors)."""
    exclude_id = family.id if family is not None else None
    cleaned_data, errors, _ = _parse_and_validate_family_base(
        post_data,
        validate_head_nid=True,
        exclude_family_id=exclude_id,
        strict=False,
    )
    return cleaned_data, errors


@transaction.atomic
def save_admin_family(cleaned_data, family=None, updated_by=None):
    """Create or update an original Family record without altering UpdateRequest status."""
    if family is None:
        if updated_by is not None:
            cleaned_data["last_updated_by"] = updated_by
        return Family.objects.create(**cleaned_data)
    for field, value in cleaned_data.items():
        setattr(family, field, value)
    if updated_by is not None:
        family.last_updated_by = updated_by
    family.save()
    return family


def _parse_children_count(raw_value, field_label, errors):
    raw = (raw_value or "").strip()
    if not raw:
        errors.append(f"حقل {field_label} إجباري.")
        return None
    try:
        value = int(raw)
    except ValueError:
        errors.append(f"{field_label} يجب أن يكون رقماً صحيحاً.")
        return None
    if value < 0:
        errors.append(f"{field_label} يجب أن يكون صفراً أو أكثر.")
        return None
    return value


def parse_and_validate_review_submission(post_data, family):
    """Validate full review form submission and return (cleaned_data, errors, form_state)."""
    cleaned_data, errors, family_size_raw = _parse_and_validate_family_base(
        post_data, validate_head_nid=False
    )

    # Children counts (beneficiary-only strict validation)
    male_children_raw = post_data.get("male_children_count", "").strip()
    female_children_raw = post_data.get("female_children_count", "").strip()
    male_children_count = _parse_children_count(
        male_children_raw, "عدد الأبناء الذكور", errors
    )
    female_children_count = _parse_children_count(
        female_children_raw, "عدد الأبناء الإناث", errors
    )
    family_size_value = cleaned_data["family_size"]
    if (
        male_children_count is not None
        and female_children_count is not None
        and family_size_value is not None
        and family_size_value >= 1
        and male_children_count + female_children_count > family_size_value
    ):
        errors.append(
            "مجموع عدد الأبناء الذكور والإناث يجب ألا يتجاوز عدد الأفراد."
        )
    cleaned_data["male_children_count"] = male_children_count
    cleaned_data["female_children_count"] = female_children_count

    # Members parsing
    member_count_raw = post_data.get("member_count", "0").strip()
    try:
        member_count = max(0, int(member_count_raw))
    except ValueError:
        member_count = 0
        errors.append("عدد بطاقات الأفراد غير صالح.")
    if member_count > MAX_MEMBER_CARDS:
        # Rejected before parsing any card, so a huge count cannot load the server.
        member_count = 0
        errors.append(f"لا يمكن إضافة أكثر من {MAX_MEMBER_CARDS} فرداً في الطلب.")

    cleaned_members = []
    member_namespaces = []
    seen_national_ids = set()
    for idx in range(member_count):
        c_member, ns_member = _parse_member_card(
            post_data, idx, errors, seen_national_ids
        )
        cleaned_members.append(c_member)
        member_namespaces.append(ns_member)

    cleaned_data["members"] = cleaned_members

    head_gender = cleaned_data["head_gender"]
    marital_status = cleaned_data["marital_status"]
    housing_status = cleaned_data["housing_status"]
    head_injury_type = cleaned_data["head_injury_type"]
    head_special_case_type = cleaned_data["head_special_case_type"]
    spouse_injury_type = cleaned_data["spouse_injury_type"]
    spouse_special_case_type = cleaned_data["spouse_special_case_type"]
    family_size = cleaned_data["family_size"]

    source_ns = SimpleNamespace(
        head_national_id=family.head_national_id,
        head_full_name=cleaned_data["head_full_name"],
        head_gender_id=head_gender.id if head_gender else None,
        head_birth_date=cleaned_data["head_birth_date"],
        marital_status_id=marital_status.id if marital_status else None,
        mobile_1=cleaned_data["mobile_1"],
        mobile_2=cleaned_data["mobile_2"],
        family_size=family_size if family_size is not None else family_size_raw,
        male_children_count=(
            male_children_count if male_children_count is not None else male_children_raw
        ),
        female_children_count=(
            female_children_count
            if female_children_count is not None
            else female_children_raw
        ),
        housing_status_id=housing_status.id if housing_status else None,
        head_is_injured=cleaned_data["head_is_injured"],
        head_injury_date=cleaned_data["head_injury_date"],
        head_injury_type_id=head_injury_type.id if head_injury_type else None,
        head_injury_notes=cleaned_data["head_injury_notes"],
        head_is_special_case=cleaned_data["head_is_special_case"],
        head_special_case_type_id=(
            head_special_case_type.id if head_special_case_type else None
        ),
        head_special_case_notes=cleaned_data["head_special_case_notes"],
        spouse_national_id=cleaned_data["spouse_national_id"],
        spouse_full_name=cleaned_data["spouse_full_name"],
        spouse_is_injured=cleaned_data["spouse_is_injured"],
        spouse_injury_date=cleaned_data["spouse_injury_date"],
        spouse_injury_type_id=(
            spouse_injury_type.id if spouse_injury_type else None
        ),
        spouse_injury_notes=cleaned_data["spouse_injury_notes"],
        spouse_is_martyr=cleaned_data["spouse_is_martyr"],
        spouse_martyrdom_date=cleaned_data["spouse_martyrdom_date"],
        spouse_is_special_case=cleaned_data["spouse_is_special_case"],
        spouse_special_case_type_id=(
            spouse_special_case_type.id if spouse_special_case_type else None
        ),
        spouse_special_case_notes=cleaned_data["spouse_special_case_notes"],
    )
    form_state = {"source": source_ns, "members": member_namespaces}
    return cleaned_data, errors, form_state


@transaction.atomic
def save_update_request(family, cleaned_data):
    """Create or update staging UpdateRequest and UpdateRequestMember records atomically."""
    members_data = cleaned_data.pop("members")
    update_request, _ = UpdateRequest.objects.update_or_create(
        family=family,
        defaults={
            **cleaned_data,
            "status": UpdateRequest.Status.PENDING,
            "rejection_note": "",
            "reviewed_by": None,
            "reviewed_at": None,
        },
    )
    update_request.members.all().delete()
    for member in members_data:
        UpdateRequestMember.objects.create(update_request=update_request, **member)
    return update_request


FAMILY_DIFF_FIELDS = [
    ("head_full_name", "اسم رب الأسرة رباعي", "text"),
    ("head_gender", "الجنس", "fk"),
    ("head_birth_date", "تاريخ ميلاد رب الأسرة", "date"),
    ("marital_status", "الحالة الاجتماعية", "fk"),
    ("mobile_1", "رقم الجوال 1", "text"),
    ("mobile_2", "رقم الجوال 2", "text"),
    ("family_size", "عدد الأفراد", "int"),
    ("male_children_count", "عدد الأبناء الذكور", "int"),
    ("female_children_count", "عدد الأبناء الإناث", "int"),
    ("housing_status", "وضع السكن", "fk"),
    ("head_is_injured", "رب الأسرة جريح", "bool"),
    ("head_injury_date", "تاريخ إصابة رب الأسرة", "date"),
    ("head_injury_type", "نوع إصابة رب الأسرة", "fk"),
    ("head_injury_notes", "وصف إصابة رب الأسرة", "text"),
    ("head_is_special_case", "رب الأسرة حالة خاصة", "bool"),
    ("head_special_case_type", "نوع الحالة الخاصة لرب الأسرة", "fk"),
    ("head_special_case_notes", "وصف الحالة الخاصة لرب الأسرة", "text"),
    ("spouse_national_id", "رقم هوية الزوج/الزوجة", "text"),
    ("spouse_full_name", "اسم الزوج/الزوجة", "text"),
    ("spouse_is_injured", "الزوج/الزوجة جريح", "bool"),
    ("spouse_injury_date", "تاريخ إصابة الزوج/الزوجة", "date"),
    ("spouse_injury_type", "نوع إصابة الزوج/الزوجة", "fk"),
    ("spouse_injury_notes", "وصف إصابة الزوج/الزوجة", "text"),
    ("spouse_is_martyr", "الزوج/الزوجة شهيد", "bool"),
    ("spouse_martyrdom_date", "تاريخ استشهاد الزوج/الزوجة", "date"),
    ("spouse_is_special_case", "الزوج/الزوجة حالة خاصة", "bool"),
    ("spouse_special_case_type", "نوع الحالة الخاصة للزوج/الزوجة", "fk"),
    ("spouse_special_case_notes", "وصف الحالة الخاصة للزوج/الزوجة", "text"),
]

MEMBER_DIFF_FIELDS = [
    ("full_name", "اسم الفرد", "text"),
    ("gender", "الجنس", "fk"),
    ("is_orphan", "يتيم", "bool"),
    ("is_child", "طفل", "bool"),
    ("birth_date", "تاريخ الميلاد", "date"),
    ("is_injured", "جريح", "bool"),
    ("injury_date", "تاريخ الإصابة", "date"),
    ("injury_type", "نوع الإصابة", "fk"),
    ("injury_notes", "وصف الإصابة", "text"),
    ("is_martyr", "شهيد", "bool"),
    ("martyrdom_date", "تاريخ الاستشهاد", "date"),
    ("is_special_case", "حالة خاصة", "bool"),
    ("special_case_type", "نوع الحالة الخاصة", "fk"),
    ("special_case_notes", "وصف الحالة الخاصة", "text"),
]

BASE_FAMILY_COPY_FIELDS = [field for field, _, _ in FAMILY_DIFF_FIELDS]
BASE_MEMBER_COPY_FIELDS = ["national_id"] + [field for field, _, _ in MEMBER_DIFF_FIELDS]


def _extract_comparable_and_display(obj, field, field_type):
    if field_type == "fk":
        fk_id = getattr(obj, f"{field}_id")
        fk_obj = getattr(obj, field)
        return fk_id, (fk_obj.name_ar if fk_obj else "-")
    val = getattr(obj, field)
    if field_type == "bool":
        return bool(val), ("نعم" if val else "لا")
    if field_type == "date":
        return val, (val.isoformat() if val else "-")
    if field_type == "int":
        return val, (str(val) if val is not None else "-")
    normalized = (val or "").strip() if isinstance(val, str) else (val or "")
    return normalized, (normalized if normalized else "-")


def _compute_field_changes(old_obj, new_obj, field_specs):
    changes = {}
    for field, label, field_type in field_specs:
        old_val, old_disp = _extract_comparable_and_display(old_obj, field, field_type)
        new_val, new_disp = _extract_comparable_and_display(new_obj, field, field_type)
        if old_val != new_val:
            changes[field] = {
                "label": label,
                "old_value": old_val,
                "new_value": new_val,
                "old_display": old_disp,
                "new_display": new_disp,
            }
    return changes


def build_request_diff(family, update_request):
    """Compare original Family/FamilyMember against UpdateRequest/UpdateRequestMember."""
    family_changes = _compute_field_changes(family, update_request, FAMILY_DIFF_FIELDS)

    orig_members = {
        m.national_id: m
        for m in family.members.select_related(
            "gender", "injury_type", "special_case_type"
        ).all()
    }
    req_members = list(
        update_request.members.select_related(
            "gender", "injury_type", "special_case_type"
        ).order_by("id")
    )

    member_diffs = []
    seen_nids = set()
    for req_member in req_members:
        seen_nids.add(req_member.national_id)
        orig_member = orig_members.get(req_member.national_id)
        if orig_member is None:
            member_diffs.append(
                {
                    "member": req_member,
                    "national_id": req_member.national_id,
                    "change_type": "new",
                    "changed_fields": {},
                }
            )
        else:
            changed_fields = _compute_field_changes(
                orig_member, req_member, MEMBER_DIFF_FIELDS
            )
            member_diffs.append(
                {
                    "member": req_member,
                    "national_id": req_member.national_id,
                    "change_type": "modified" if changed_fields else "unchanged",
                    "changed_fields": changed_fields,
                }
            )

    removed_members = [
        m for nid, m in orig_members.items() if nid not in seen_nids
    ]

    has_changes = bool(
        family_changes
        or removed_members
        or any(item["change_type"] != "unchanged" for item in member_diffs)
    )
    return {
        "family_changes": family_changes,
        "member_diffs": member_diffs,
        "removed_members": removed_members,
        "has_changes": has_changes,
    }


@transaction.atomic
def approve_update_request(update_request, reviewer):
    """Approve a pending UpdateRequest, migrate its data to Family/FamilyMember, and record reviewer."""
    locked_req = (
        UpdateRequest.objects.select_for_update()
        .select_related("family")
        .get(pk=update_request.pk)
    )
    if locked_req.status != UpdateRequest.Status.PENDING:
        raise ValidationError("لا يمكن قبول طلب ليس في حالة قيد المراجعة.")

    family = locked_req.family
    for field in BASE_FAMILY_COPY_FIELDS:
        setattr(family, field, getattr(locked_req, field))
    family.last_updated_by = reviewer
    family.save()

    family.members.all().delete()
    new_members = []
    for req_member in locked_req.members.order_by("id"):
        member_kwargs = {field: getattr(req_member, field) for field in BASE_MEMBER_COPY_FIELDS}
        new_members.append(FamilyMember(family=family, **member_kwargs))
    if new_members:
        FamilyMember.objects.bulk_create(new_members)

    locked_req.status = UpdateRequest.Status.APPROVED
    locked_req.rejection_note = ""
    locked_req.reviewed_by = reviewer
    locked_req.reviewed_at = timezone.now()
    locked_req.save()
    return locked_req


@transaction.atomic
def reject_update_request(update_request, reviewer, note=""):
    """Reject a pending UpdateRequest with an optional note without modifying Family."""
    note = (note or "").strip()
    if len(note) > MAX_NOTES_LENGTH:
        raise ValidationError(
            f"ملاحظة الرفض يجب ألا تزيد عن {MAX_NOTES_LENGTH} حرفاً."
        )
    locked_req = UpdateRequest.objects.select_for_update().get(pk=update_request.pk)
    if locked_req.status != UpdateRequest.Status.PENDING:
        raise ValidationError("لا يمكن رفض طلب ليس في حالة قيد المراجعة.")

    locked_req.status = UpdateRequest.Status.REJECTED
    locked_req.rejection_note = note
    locked_req.reviewed_by = reviewer
    locked_req.reviewed_at = timezone.now()
    locked_req.save()
    return locked_req


@transaction.atomic
def reopen_update_request(update_request, reviewer, note):
    """Reopen an approved UpdateRequest as rejected with a mandatory note without modifying Family."""
    note = (note or "").strip()
    if not note:
        raise ValidationError("ملاحظة إعادة فتح الطلب إجبارية.")
    if len(note) > MAX_NOTES_LENGTH:
        raise ValidationError(
            f"ملاحظة إعادة فتح الطلب يجب ألا تزيد عن {MAX_NOTES_LENGTH} حرفاً."
        )
    locked_req = UpdateRequest.objects.select_for_update().get(pk=update_request.pk)
    if locked_req.status != UpdateRequest.Status.APPROVED:
        raise ValidationError("لا يمكن إعادة فتح طلب ليس في حالة تم قبوله.")

    locked_req.status = UpdateRequest.Status.REJECTED
    locked_req.rejection_note = note
    locked_req.reviewed_by = reviewer
    locked_req.reviewed_at = timezone.now()
    locked_req.save()
    return locked_req


EDITABLE_LOOKUPS = {
    "housing_status": (HousingStatus, "وضع السكن"),
    "special_case_type": (SpecialCaseType, "نوع الحالة الخاصة"),
    "injury_type": (InjuryType, "نوع الإصابة"),
}


def get_editable_lookup_spec(lookup_key):
    """Return (model_cls, label_ar) for an editable lookup key or raise ValidationError."""
    spec = EDITABLE_LOOKUPS.get(lookup_key)
    if spec is None:
        raise ValidationError("هذه القائمة المنسدلة غير متاحة للتعديل من صفحة الإعدادات.")
    return spec


def count_lookup_usage(lookup_key, item_id):
    """Count references to a lookup item across Family, UpdateRequest, and member tables."""
    get_editable_lookup_spec(lookup_key)
    if lookup_key == "housing_status":
        return (
            Family.objects.filter(housing_status_id=item_id).count()
            + UpdateRequest.objects.filter(housing_status_id=item_id).count()
        )
    if lookup_key == "special_case_type":
        return (
            Family.objects.filter(
                Q(head_special_case_type_id=item_id) | Q(spouse_special_case_type_id=item_id)
            ).count()
            + UpdateRequest.objects.filter(
                Q(head_special_case_type_id=item_id) | Q(spouse_special_case_type_id=item_id)
            ).count()
            + FamilyMember.objects.filter(special_case_type_id=item_id).count()
            + UpdateRequestMember.objects.filter(special_case_type_id=item_id).count()
        )
    if lookup_key == "injury_type":
        return (
            Family.objects.filter(
                Q(head_injury_type_id=item_id) | Q(spouse_injury_type_id=item_id)
            ).count()
            + UpdateRequest.objects.filter(
                Q(head_injury_type_id=item_id) | Q(spouse_injury_type_id=item_id)
            ).count()
            + FamilyMember.objects.filter(injury_type_id=item_id).count()
            + UpdateRequestMember.objects.filter(injury_type_id=item_id).count()
        )
    return 0


def _generate_unique_lookup_code(model_cls, lookup_key):
    """Generate a unique ASCII code for a newly added lookup item."""
    for _ in range(20):
        candidate = f"{lookup_key}_{uuid.uuid4().hex[:8]}"[:50]
        if not model_cls.objects.filter(code=candidate).exists():
            return candidate
    raise ValidationError("تعذر توليد معرّف فريد للقيمة الجديدة، يرجى المحاولة مجدداً.")


def _validate_lookup_name(model_cls, name_ar, exclude_id=None):
    cleaned = (name_ar or "").strip()
    if not cleaned:
        raise ValidationError("الاسم بالعربي إجباري.")
    if len(cleaned) > 100:
        raise ValidationError("الاسم بالعربي يجب ألا يتجاوز 100 حرف.")
    dup_qs = model_cls.objects.filter(name_ar=cleaned)
    if exclude_id is not None:
        dup_qs = dup_qs.exclude(id=exclude_id)
    if dup_qs.exists():
        raise ValidationError("هذه القيمة موجودة بالفعل في القائمة.")
    return cleaned


def create_lookup_item(lookup_key, name_ar):
    """Create a new item in an editable lookup table with auto-generated code and sort_order."""
    model_cls, _ = get_editable_lookup_spec(lookup_key)
    cleaned_name = _validate_lookup_name(model_cls, name_ar)
    max_order = model_cls.objects.aggregate(max_order=Max("sort_order"))["max_order"] or 0
    code = _generate_unique_lookup_code(model_cls, lookup_key)
    return model_cls.objects.create(
        name_ar=cleaned_name,
        code=code,
        is_active=True,
        sort_order=max_order + 1,
    )


def update_lookup_item(lookup_key, item_id, name_ar):
    """Update the Arabic display name of an item in an editable lookup table."""
    model_cls, _ = get_editable_lookup_spec(lookup_key)
    item = model_cls.objects.get(pk=item_id)
    cleaned_name = _validate_lookup_name(model_cls, name_ar, exclude_id=item.id)
    item.name_ar = cleaned_name
    item.save(update_fields=["name_ar"])
    return item


def delete_lookup_item(lookup_key, item_id):
    """Delete an unused item from an editable lookup table; block deletion if referenced."""
    model_cls, _ = get_editable_lookup_spec(lookup_key)
    item = model_cls.objects.get(pk=item_id)
    usage_count = count_lookup_usage(lookup_key, item.id)
    if usage_count > 0:
        raise ValidationError(
            "لا يمكن حذف هذه القيمة لأنها مستخدمة في سجلات قائمة. يمكنك تعطيلها بدلاً من ذلك."
        )
    item.delete()


def toggle_lookup_item_active(lookup_key, item_id):
    """Toggle is_active for an item in an editable lookup table."""
    model_cls, _ = get_editable_lookup_spec(lookup_key)
    item = model_cls.objects.get(pk=item_id)
    item.is_active = not item.is_active
    item.save(update_fields=["is_active"])
    return item


def change_staff_password(user, current_password, new_password, confirm_password):
    """Validate and update a staff user's own password (minimum 8 chars only)."""
    if not current_password or not user.check_password(current_password):
        raise ValidationError("كلمة المرور الحالية غير صحيحة.")
    if not new_password or len(new_password) < 8:
        raise ValidationError("كلمة المرور الجديدة يجب ألا تقل عن 8 أحرف.")
    if new_password != confirm_password:
        raise ValidationError("كلمة المرور الجديدة وتأكيدها غير متطابقين.")
    user.set_password(new_password)
    user.save(update_fields=["password"])
    return user


def create_reviewer_account(username, password):
    """Create a staff reviewer account (is_staff=True, is_superuser=False)."""
    cleaned_username = (username or "").strip()
    if len(cleaned_username) < 2:
        raise ValidationError("اسم المستخدم يجب ألا يقل عن حرفين.")
    User = get_user_model()
    if User.objects.filter(username=cleaned_username).exists():
        raise ValidationError("اسم المستخدم مسجل بالفعل.")
    if not password or len(password) < 8:
        raise ValidationError("كلمة المرور يجب ألا تقل عن 8 أحرف.")
    return User.objects.create_user(
        username=cleaned_username,
        password=password,
        is_staff=True,
        is_superuser=False,
        is_active=True,
    )


def delete_reviewer_account(user_id, primary_admin_username):
    """Delete a staff reviewer account while protecting the primary admin account."""
    User = get_user_model()
    user = User.objects.get(pk=user_id, is_staff=True)
    if primary_admin_username and user.username == primary_admin_username:
        raise ValidationError("لا يمكن حذف حساب الأدمن الرئيسي.")
    user.delete()


# ---------------------------------------------------------------------------
# Login brute-force lockout (docs/PRD.md 7.3)
# ---------------------------------------------------------------------------

LOGIN_LOCKED_ERROR_TEMPLATE = (
    "تم إيقاف تسجيل الدخول مؤقتاً بسبب كثرة المحاولات الخاطئة، "
    "يرجى المحاولة بعد {minutes} دقيقة أو مراجعة المسؤول"
)


LOGIN_DAILY_LOCKED_ERROR_TEMPLATE = (
    "تم إيقاف تسجيل الدخول بهذا الرقم بسبب كثرة المحاولات الخاطئة، "
    "يرجى المحاولة بعد {hours} ساعة أو مراجعة المسؤول"
)


def get_login_locked_message():
    return LOGIN_LOCKED_ERROR_TEMPLATE.format(minutes=settings.LOGIN_LOCKOUT_MINUTES)


def get_login_daily_locked_message():
    return LOGIN_DAILY_LOCKED_ERROR_TEMPLATE.format(hours=settings.LOGIN_DAILY_LOCKOUT_HOURS)


def get_client_ip(request):
    """Return the client IP: first X-Forwarded-For value (set by Vercel), else REMOTE_ADDR."""
    forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded_for:
        first = forwarded_for.split(",")[0].strip()
        if first:
            return first
    return request.META.get("REMOTE_ADDR", "") or "unknown"


def beneficiary_lockout_key(national_id):
    return f"ben-id:{national_id}"[:150]


def staff_lockout_key(username):
    return f"staff-user:{username.lower()}"[:150]


def ip_lockout_key(ip_address):
    return f"ip:{ip_address}"[:150]


def daily_lockout_key(identifier_key):
    """Separate LoginAttempt key for the daily limit of one identifier (amendment 5, 5.5)."""
    return f"daily:{identifier_key}"[:150]


def is_login_locked(*keys):
    """True if any of the given keys is currently locked."""
    keys = [key for key in keys if key]
    if not keys:
        return False
    return LoginAttempt.objects.filter(
        key__in=keys, locked_until__gt=timezone.now()
    ).exists()


def get_login_lock_error(identifier_key, ip_key):
    """Return the lock message if the identifier or IP is locked, else None.

    The daily lock (amendment 5, 5.5) is checked first so its own message is shown.
    """
    if identifier_key and is_login_locked(daily_lockout_key(identifier_key)):
        return get_login_daily_locked_message()
    if is_login_locked(identifier_key, ip_key):
        return get_login_locked_message()
    return None


def _record_failure(key, max_failures, window, use_window, lock_from_first=False):
    """Count one failure for key and lock it once max_failures is reached.

    use_window=False: consecutive count. use_window=True: failures count only within
    `window` of the first one. The lock lasts `window` from the last failure, or with
    lock_from_first=True until the window of the first failure ends (daily limit).
    """
    now = timezone.now()
    with transaction.atomic():
        attempt, _ = LoginAttempt.objects.select_for_update().get_or_create(key=key)
        lock_expired = attempt.locked_until is not None and attempt.locked_until <= now
        window_expired = use_window and (
            attempt.first_failure_at is None or attempt.first_failure_at <= now - window
        )
        if lock_expired or window_expired or attempt.failures == 0:
            attempt.failures = 0
            attempt.first_failure_at = now
            attempt.locked_until = None
        attempt.failures += 1
        if attempt.failures >= max_failures:
            attempt.locked_until = (attempt.first_failure_at if lock_from_first else now) + window
        attempt.save()


def record_login_failure(identifier_key, ip_key):
    """Count a failed login for the identifier (consecutive and daily) and the IP (window)."""
    short_window = timedelta(minutes=settings.LOGIN_LOCKOUT_MINUTES)
    if identifier_key:
        _record_failure(
            identifier_key, settings.LOGIN_LOCKOUT_MAX_FAILURES, short_window, use_window=False
        )
        _record_failure(
            daily_lockout_key(identifier_key),
            settings.LOGIN_DAILY_MAX_FAILURES,
            timedelta(hours=settings.LOGIN_DAILY_LOCKOUT_HOURS),
            use_window=True,
            lock_from_first=True,
        )
    if ip_key:
        _record_failure(
            ip_key, settings.LOGIN_LOCKOUT_IP_MAX_FAILURES, short_window, use_window=True
        )


def reset_login_failures(identifier_key):
    """A successful login clears the identifier counters, consecutive and daily
    (the IP counter keeps its window)."""
    LoginAttempt.objects.filter(
        key__in=[identifier_key, daily_lockout_key(identifier_key)]
    ).delete()
