from datetime import date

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
    UpdateRequest,
    UpdateRequestMember,
)


class Command(BaseCommand):
    help = "تهيئة بيانات أسر تجريبية متنوعة للتطوير والاختبار (idempotent)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "أمر seed_demo_data مخصص للتطوير فقط ولا يعمل عند DJANGO_DEBUG=False "
                "(بيئة الإنتاج). لم تُكتب أي بيانات."
            )
        self._seed()

    @transaction.atomic
    def _seed(self):
        try:
            male = Gender.objects.get(code="male")
            female = Gender.objects.get(code="female")
            married = MaritalStatus.objects.get(code="married")
            single = MaritalStatus.objects.get(code="single")
            widowed = MaritalStatus.objects.get(code="widowed")
            divorced = MaritalStatus.objects.get(code="divorced")
            tent = HousingStatus.objects.get(code="tent")
            displaced_home = HousingStatus.objects.get(code="displaced_home")
            partially_damaged = HousingStatus.objects.get(code="partially_damaged")
            rented = HousingStatus.objects.get(code="rented")
            intact_home = HousingStatus.objects.get(code="intact_home")
            disability = SpecialCaseType.objects.get(code="disability")
            elderly = SpecialCaseType.objects.get(code="elderly")
            heart_disease = SpecialCaseType.objects.get(code="heart_disease")
            fractures_shrapnel = InjuryType.objects.get(code="fractures_shrapnel")
            mobility_impairment = InjuryType.objects.get(code="mobility_impairment")
        except (
            Gender.DoesNotExist,
            MaritalStatus.DoesNotExist,
            HousingStatus.DoesNotExist,
            SpecialCaseType.DoesNotExist,
            InjuryType.DoesNotExist,
        ) as exc:
            raise CommandError(
                "الجداول المرجعية غير مكتملة. يرجى تشغيل `manage.py migrate` أولاً."
            ) from exc

        demo_families = [
            {
                "head_national_id": "100000001",
                "defaults": {
                    "head_full_name": "أحمد محمد حسن خليل",
                    "head_gender": male,
                    "head_birth_date": date(1985, 3, 12),
                    "marital_status": married,
                    "mobile_1": "0591000001",
                    "mobile_2": "0561000001",
                    "family_size": 5,
                    "male_children_count": 2,
                    "female_children_count": 1,
                    "housing_status": tent,
                    "head_is_injured": False,
                    "head_is_special_case": False,
                    "spouse_national_id": "200000001",
                    "spouse_full_name": "فاطمة علي محمود",
                },
                "members": [
                    {
                        "national_id": "300000001",
                        "defaults": {
                            "full_name": "يوسف أحمد محمد",
                            "gender": male,
                            "is_child": True,
                            "birth_date": date(2016, 5, 10),
                        },
                    },
                    {
                        "national_id": "300000002",
                        "defaults": {
                            "full_name": "مريم أحمد محمد",
                            "gender": female,
                            "is_orphan": True,
                            "is_child": True,
                            "birth_date": date(2018, 8, 22),
                        },
                    },
                    {
                        "national_id": "300000003",
                        "defaults": {
                            "full_name": "عمر أحمد محمد",
                            "gender": male,
                            "is_injured": True,
                            "injury_date": date(2024, 1, 15),
                            "injury_type": fractures_shrapnel,
                            "injury_notes": "إصابة بشظايا في الساق",
                        },
                    },
                ],
                "update_request": None,
            },
            {
                "head_national_id": "100000002",
                "defaults": {
                    "head_full_name": "سعاد إبراهيم سالم يوسف",
                    "head_gender": female,
                    "head_birth_date": date(1990, 7, 25),
                    "marital_status": widowed,
                    "mobile_1": "0591000002",
                    "mobile_2": None,
                    "family_size": 3,
                    "male_children_count": 1,
                    "female_children_count": 1,
                    "housing_status": displaced_home,
                    "spouse_national_id": "200000002",
                    "spouse_full_name": "خالد ناصر عمر",
                    "spouse_is_martyr": True,
                    "spouse_martyrdom_date": date(2023, 11, 5),
                },
                "members": [
                    {
                        "national_id": "300000004",
                        "defaults": {
                            "full_name": "آدم خالد ناصر",
                            "gender": male,
                            "is_orphan": True,
                            "is_child": True,
                            "birth_date": date(2017, 3, 12),
                        },
                    },
                    {
                        "national_id": "300000005",
                        "defaults": {
                            "full_name": "لينا خالد ناصر",
                            "gender": female,
                            "is_orphan": True,
                            "birth_date": date(2009, 9, 1),
                        },
                    },
                ],
                "update_request": None,
            },
            {
                "head_national_id": "100000003",
                "defaults": {
                    "head_full_name": "سامي عبد الله رزق حمد",
                    "head_gender": male,
                    "head_birth_date": date(1998, 1, 5),
                    "marital_status": single,
                    "mobile_1": "0591000003",
                    "mobile_2": None,
                    "family_size": 1,
                    "male_children_count": 0,
                    "female_children_count": 0,
                    "housing_status": partially_damaged,
                    "head_is_injured": True,
                    "head_injury_date": date(2024, 2, 20),
                    "head_injury_type": mobility_impairment,
                    "head_injury_notes": "إصابة في الفقرات القطنية",
                    "head_is_special_case": True,
                    "head_special_case_type": disability,
                    "head_special_case_notes": "إعاقة حركية جزئية نتيجة الإصابة",
                    "spouse_national_id": None,
                    "spouse_full_name": "",
                },
                "members": [],
                "update_request": None,
            },
            {
                "head_national_id": "100000004",
                "defaults": {
                    "head_full_name": "هدى كمال فؤاد صالح",
                    "head_gender": female,
                    "head_birth_date": date(1979, 11, 30),
                    "marital_status": divorced,
                    "mobile_1": "0591000004",
                    "mobile_2": "0592000004",
                    "family_size": 2,
                    "male_children_count": 0,
                    "female_children_count": 1,
                    "housing_status": rented,
                    "spouse_national_id": None,
                    "spouse_full_name": "",
                },
                "members": [
                    {
                        "national_id": "300000006",
                        "defaults": {
                            "full_name": "زينب طارق حسن",
                            "gender": female,
                            "is_child": True,
                            "is_special_case": True,
                            "birth_date": date(2015, 7, 19),
                            "special_case_type": heart_disease,
                            "special_case_notes": "متابعة دورية في عيادة القلب",
                        },
                    },
                ],
                "update_request": {
                    "status": UpdateRequest.Status.PENDING,
                    "fields": {
                        "head_full_name": "هدى كمال فؤاد صالح",
                        "head_gender": female,
                        "head_birth_date": date(1979, 11, 30),
                        "marital_status": divorced,
                        "mobile_1": "0591000004",
                        "mobile_2": "0592000004",
                        "family_size": 3,
                        "male_children_count": 0,
                        "female_children_count": 1,
                        "housing_status": rented,
                    },
                    "members": [
                        {
                            "national_id": "300000006",
                            "defaults": {
                                "full_name": "زينب طارق حسن",
                                "gender": female,
                                "is_child": True,
                                "is_special_case": True,
                                "birth_date": date(2015, 7, 19),
                                "special_case_type": heart_disease,
                                "special_case_notes": "تحديث: تحتاج علاج شهري منتظم",
                            },
                        },
                    ],
                },
            },
            {
                "head_national_id": "100000005",
                "defaults": {
                    "head_full_name": "ماجد مصطفى رشيد داود",
                    "head_gender": male,
                    "head_birth_date": date(1988, 5, 18),
                    "marital_status": married,
                    "mobile_1": "0591000005",
                    "mobile_2": None,
                    "family_size": 4,
                    "male_children_count": 1,
                    "female_children_count": 1,
                    "housing_status": intact_home,
                    "head_is_special_case": True,
                    "head_special_case_type": elderly,
                    "spouse_national_id": "200000005",
                    "spouse_full_name": "نادية سعيد جميل",
                },
                "members": [
                    {
                        "national_id": "300000007",
                        "defaults": {
                            "full_name": "بلال ماجد مصطفى",
                            "gender": male,
                            "is_martyr": True,
                            "martyrdom_date": date(2024, 4, 2),
                        },
                    },
                ],
                "update_request": {
                    "status": UpdateRequest.Status.APPROVED,
                    "fields": {
                        "head_full_name": "ماجد مصطفى رشيد داود",
                        "head_gender": male,
                        "head_birth_date": date(1988, 6, 18),
                        "marital_status": married,
                        "mobile_1": "0591000005",
                        "mobile_2": None,
                        "family_size": 4,
                        "male_children_count": 1,
                        "female_children_count": 1,
                        "housing_status": intact_home,
                        "head_is_special_case": True,
                        "head_special_case_type": elderly,
                        "spouse_national_id": "200000005",
                        "spouse_full_name": "نادية سعيد جميل",
                    },
                    "members": [
                        {
                            "national_id": "300000007",
                            "defaults": {
                                "full_name": "بلال ماجد مصطفى",
                                "gender": male,
                                "is_martyr": True,
                                "martyrdom_date": date(2024, 4, 2),
                            },
                        },
                    ],
                },
            },
        ]

        created_count = 0
        for item in demo_families:
            family, created = Family.objects.update_or_create(
                head_national_id=item["head_national_id"],
                defaults=item["defaults"],
            )
            if created:
                created_count += 1

            for member_data in item["members"]:
                FamilyMember.objects.update_or_create(
                    family=family,
                    national_id=member_data["national_id"],
                    defaults=member_data["defaults"],
                )

            req_data = item["update_request"]
            if req_data is not None:
                req, _ = UpdateRequest.objects.update_or_create(
                    family=family,
                    defaults={
                        "status": req_data["status"],
                        **req_data["fields"],
                    },
                )
                for req_member in req_data["members"]:
                    UpdateRequestMember.objects.update_or_create(
                        update_request=req,
                        national_id=req_member["national_id"],
                        defaults=req_member["defaults"],
                    )

        self.stdout.write(
            self.style.SUCCESS(
                f"تمت تهيئة البيانات التجريبية بنجاح (أسر جديدة: {created_count}، إجمالي الأسر التجريبية: {len(demo_families)})."
            )
        )
