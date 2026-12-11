from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.test import TestCase

from .models import (
    Family,
    FamilyMember,
    Gender,
    HousingStatus,
    MaritalStatus,
    SpecialCaseType,
    UpdateRequest,
    UpdateRequestMember,
)


class LookupAndModelConstraintFailureTests(TestCase):
    """Failure-first tests for lookup uniqueness, protected FKs, and model constraints."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.special_elderly = SpecialCaseType.objects.get(code="elderly")

        self.family = Family.objects.create(
            head_national_id="123456789",
            head_full_name="أحمد محمد علي حسن",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591234567",
            family_size=4,
            housing_status=self.housing_tent,
        )

    def test_lookup_duplicate_code_fails(self):
        with self.assertRaises(IntegrityError):
            Gender.objects.create(code="male", name_ar="ذكر مكرر")

    def test_lookup_duplicate_name_ar_fails(self):
        with self.assertRaises(IntegrityError):
            MaritalStatus.objects.create(code="married_dup", name_ar="متزوج/ة")

    def test_family_duplicate_head_national_id_fails(self):
        with self.assertRaises(IntegrityError):
            Family.objects.create(
                head_national_id="123456789",
                head_full_name="شخص آخر",
                head_gender=self.gender_male,
                marital_status=self.marital_married,
                mobile_1="0599999999",
                family_size=2,
                housing_status=self.housing_tent,
            )

    def test_family_member_duplicate_national_id_in_same_family_fails(self):
        FamilyMember.objects.create(
            family=self.family,
            national_id="987654321",
            full_name="خالد أحمد محمد",
            is_child=True,
        )
        with self.assertRaises(IntegrityError):
            FamilyMember.objects.create(
                family=self.family,
                national_id="987654321",
                full_name="خالد أحمد محمد",
                is_orphan=True,
            )

    def test_update_request_one_to_one_duplicate_fails(self):
        UpdateRequest.objects.create(
            family=self.family,
            head_full_name=self.family.head_full_name,
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1=self.family.mobile_1,
            family_size=self.family.family_size,
            housing_status=self.housing_tent,
        )
        with self.assertRaises(IntegrityError):
            UpdateRequest.objects.create(
                family=self.family,
                head_full_name=self.family.head_full_name,
                head_gender=self.gender_male,
                marital_status=self.marital_married,
                mobile_1=self.family.mobile_1,
                family_size=self.family.family_size,
                housing_status=self.housing_tent,
            )

    def test_update_request_member_duplicate_national_id_fails(self):
        req = UpdateRequest.objects.create(
            family=self.family,
            head_full_name=self.family.head_full_name,
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1=self.family.mobile_1,
            family_size=self.family.family_size,
            housing_status=self.housing_tent,
        )
        UpdateRequestMember.objects.create(
            update_request=req,
            national_id="111222333",
            full_name="سارة أحمد",
            is_child=True,
        )
        with self.assertRaises(IntegrityError):
            UpdateRequestMember.objects.create(
                update_request=req,
                national_id="111222333",
                full_name="سارة أحمد",
                is_orphan=True,
            )

    def test_deleting_referenced_lookup_is_protected(self):
        with self.assertRaises(ProtectedError):
            self.gender_male.delete()
        with self.assertRaises(ProtectedError):
            self.marital_married.delete()
        with self.assertRaises(ProtectedError):
            self.housing_tent.delete()


class LookupSeedAndModelSuccessTests(TestCase):
    """Success tests for seeded lookup tables and model creation."""

    def test_initial_lookup_tables_seeded(self):
        self.assertEqual(Gender.objects.count(), 2)
        self.assertEqual(MaritalStatus.objects.count(), 4)
        self.assertEqual(HousingStatus.objects.count(), 6)
        self.assertEqual(SpecialCaseType.objects.count(), 4)

        self.assertSetEqual(
            set(Gender.objects.values_list("code", flat=True)),
            {"male", "female"},
        )
        self.assertSetEqual(
            set(MaritalStatus.objects.values_list("code", flat=True)),
            {"married", "single", "widowed", "divorced"},
        )
        self.assertSetEqual(
            set(HousingStatus.objects.values_list("code", flat=True)),
            {
                "tent",
                "displaced_home",
                "severely_damaged",
                "partially_damaged",
                "intact_home",
                "rented",
            },
        )
        self.assertSetEqual(
            set(SpecialCaseType.objects.values_list("code", flat=True)),
            {"heart_disease", "disability", "elderly", "blind"},
        )

    def test_create_family_and_staging_records(self):
        gender = Gender.objects.get(code="male")
        marital = MaritalStatus.objects.get(code="married")
        housing = HousingStatus.objects.get(code="rented")

        family = Family.objects.create(
            head_national_id="400100200",
            head_full_name="محمود سعيد خالد سالم",
            head_gender=gender,
            marital_status=marital,
            mobile_1="0598765432",
            family_size=3,
            housing_status=housing,
        )
        member = FamilyMember.objects.create(
            family=family,
            national_id="400100201",
            full_name="كريم محمود سعيد",
            is_child=True,
        )
        req = UpdateRequest.objects.create(
            family=family,
            head_full_name=family.head_full_name,
            head_gender=gender,
            marital_status=marital,
            mobile_1=family.mobile_1,
            family_size=4,
            housing_status=housing,
        )
        req_member = UpdateRequestMember.objects.create(
            update_request=req,
            national_id="400100201",
            full_name="كريم محمود سعيد",
            is_child=True,
        )

        self.assertEqual(req.status, UpdateRequest.Status.PENDING)
        self.assertIn("400100200", str(family))
        self.assertIn("400100201", str(member))
        self.assertIn("قيد المراجعة", str(req))
        self.assertIn("400100201", str(req_member))


class SeedDemoDataCommandTests(TestCase):
    """Tests for seed_demo_data management command (failure-first and idempotency)."""

    def test_seed_command_fails_when_lookups_missing(self):
        Gender.objects.all().delete()
        with self.assertRaises(CommandError):
            call_command("seed_demo_data", stdout=StringIO())

    def test_seed_command_creates_diverse_data_and_is_idempotent(self):
        out = StringIO()
        call_command("seed_demo_data", stdout=out)

        self.assertEqual(Family.objects.count(), 5)
        self.assertEqual(FamilyMember.objects.count(), 7)
        self.assertEqual(UpdateRequest.objects.count(), 2)
        self.assertEqual(
            UpdateRequest.objects.filter(status=UpdateRequest.Status.PENDING).count(),
            1,
        )
        self.assertEqual(
            UpdateRequest.objects.filter(status=UpdateRequest.Status.APPROVED).count(),
            1,
        )
        self.assertEqual(UpdateRequestMember.objects.count(), 2)

        # Running the command a second time must be idempotent
        call_command("seed_demo_data", stdout=StringIO())
        self.assertEqual(Family.objects.count(), 5)
        self.assertEqual(FamilyMember.objects.count(), 7)
        self.assertEqual(UpdateRequest.objects.count(), 2)
        self.assertEqual(UpdateRequestMember.objects.count(), 2)
