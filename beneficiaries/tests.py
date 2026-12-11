from datetime import date, timedelta
from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase
from django.urls import reverse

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
from .validators import (
    validate_child_age,
    validate_mobile_last4,
    validate_mobile_number,
    validate_national_id,
    validate_not_future_date,
)
from .views import INVALID_CREDENTIALS_ERROR, SESSION_FAMILY_KEY, SPOUSE_LOGIN_ERROR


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


class ValidatorTests(TestCase):
    """Unit tests for input validators (failure-first)."""

    def test_national_id_invalid_cases_fail(self):
        invalid_ids = ["", "12345678", "1234567890", "12345abc9", "١٢٣٤٥٦٧٨٩"]
        for value in invalid_ids:
            with self.assertRaises(ValidationError):
                validate_national_id(value)

    def test_mobile_number_invalid_cases_fail(self):
        invalid_mobiles = ["", "059123456", "05912345678", "0691234567", "05912abc67"]
        for value in invalid_mobiles:
            with self.assertRaises(ValidationError):
                validate_mobile_number(value)

    def test_mobile_last4_invalid_cases_fail(self):
        for value in ["", "123", "12345", "12a4"]:
            with self.assertRaises(ValidationError):
                validate_mobile_last4(value)

    def test_future_date_fails(self):
        tomorrow = date.today() + timedelta(days=1)
        with self.assertRaises(ValidationError):
            validate_not_future_date(tomorrow)

    def test_child_age_over_15_fails(self):
        ref = date(2026, 12, 11)
        too_old = date(2011, 12, 10)  # 16 years old? No, 15 years and 1 day -> > 15!
        # Wait: 2026 - 2010 = 16 years; 2011-12-10 on 2026-12-11 is 15 years + 1 day,
        # let's test clearly 16 years old (2010-12-11)
        with self.assertRaises(ValidationError):
            validate_child_age(date(2010, 12, 11), reference_date=ref)
        with self.assertRaises(ValidationError):
            validate_child_age(too_old - timedelta(days=365), reference_date=ref)

    def test_valid_inputs_pass(self):
        validate_national_id("100000001")
        validate_mobile_number("0591234567")
        validate_mobile_last4("4567")
        today = date(2026, 12, 11)
        validate_not_future_date(today, reference_date=today)
        validate_child_age(date(2011, 12, 11), reference_date=today)  # exactly 15


class AuthFlowTests(TestCase):
    """Integration tests for login, spouse detection, CSRF, session protection, and logout."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="100000001",
            head_full_name="أحمد محمد حسن خليل",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591000001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="200000001",
            spouse_full_name="فاطمة علي محمود",
        )
        self.login_url = reverse("login")
        self.logout_url = reverse("logout")
        self.review_url = reverse("review")

    def test_tc_f01_invalid_national_id_format_rejected(self):
        response = self.client.post(
            self.login_url,
            {"national_id": "12345", "mobile_last4": "0001"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)
        self.assertContains(response, "9 أرقام إنجليزية")

    def test_tc_f02_wrong_mobile_last4_rejected_without_leaking_id(self):
        response = self.client.post(
            self.login_url,
            {"national_id": "100000001", "mobile_last4": "9999"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)
        self.assertContains(response, INVALID_CREDENTIALS_ERROR)

    def test_tc_f03_unknown_national_id_rejected(self):
        response = self.client.post(
            self.login_url,
            {"national_id": "999999999", "mobile_last4": "0001"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)
        self.assertContains(response, INVALID_CREDENTIALS_ERROR)

    def test_tc_f04_spouse_national_id_shows_specific_message(self):
        response = self.client.post(
            self.login_url,
            {"national_id": "200000001", "mobile_last4": "0001"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)
        self.assertContains(response, SPOUSE_LOGIN_ERROR)

    def test_tc_f05_unauthenticated_review_redirects_to_login(self):
        response = self.client.get(self.review_url)
        self.assertRedirects(response, self.login_url)

    def test_tc_f06_post_without_csrf_token_forbidden(self):
        csrf_client = Client(enforce_csrf_checks=True)
        response = csrf_client.post(
            self.login_url,
            {"national_id": "100000001", "mobile_last4": "0001"},
        )
        self.assertEqual(response.status_code, 403)

    def test_tc_s01_and_s09_head_login_and_logout(self):
        login_response = self.client.post(
            self.login_url,
            {"national_id": "100000001", "mobile_last4": "0001"},
        )
        self.assertRedirects(login_response, self.review_url)
        self.assertEqual(self.client.session.get(SESSION_FAMILY_KEY), self.family.id)

        review_response = self.client.get(self.review_url)
        self.assertEqual(review_response.status_code, 200)

        logout_response = self.client.post(self.logout_url)
        self.assertRedirects(logout_response, self.login_url)
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)


class ReviewPageDisplayTests(TestCase):
    """Tests for /review/ rendering, pre-fill source, status badges, and read-only mode."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.housing_rented = HousingStatus.objects.get(code="rented")

        self.family = Family.objects.create(
            head_national_id="100000001",
            head_full_name="أحمد محمد حسن خليل",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591000001",
            family_size=4,
            housing_status=self.housing_tent,
        )
        FamilyMember.objects.create(
            family=self.family,
            national_id="300000001",
            full_name="يوسف أحمد محمد",
            is_child=True,
        )
        self.review_url = reverse("review")

    def _login(self):
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def test_review_page_not_submitted_prefills_from_family(self):
        self._login()
        response = self.client.get(self.review_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "لم يقدم بعد")
        self.assertContains(response, 'value="100000001" readonly')
        self.assertContains(response, "أحمد محمد حسن خليل")
        self.assertContains(response, "يوسف أحمد محمد")
        self.assertContains(response, "حفظ وإرسال للمراجعة")

    def test_review_page_pending_prefills_from_update_request(self):
        req = UpdateRequest.objects.create(
            family=self.family,
            status=UpdateRequest.Status.PENDING,
            head_full_name="أحمد المعدل",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591000001",
            family_size=6,
            housing_status=self.housing_rented,
        )
        UpdateRequestMember.objects.create(
            update_request=req,
            national_id="300000099",
            full_name="عضو معدل",
            is_orphan=True,
        )
        self._login()
        response = self.client.get(self.review_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "قيد المراجعة")
        self.assertContains(response, "أحمد المعدل")
        self.assertContains(response, "عضو معدل")
        self.assertNotContains(response, "يوسف أحمد محمد")
        self.assertContains(response, "حفظ وإرسال للمراجعة")

    def test_review_page_approved_is_readonly(self):
        UpdateRequest.objects.create(
            family=self.family,
            status=UpdateRequest.Status.APPROVED,
            head_full_name=self.family.head_full_name,
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1=self.family.mobile_1,
            family_size=4,
            housing_status=self.housing_tent,
        )
        self._login()
        response = self.client.get(self.review_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "تم قبوله")
        self.assertContains(response, "تم قبول طلبك واعتماد البيانات")
        self.assertNotContains(response, "حفظ وإرسال للمراجعة")
        self.assertNotContains(response, "إضافة فرد")

    def test_inactive_lookup_not_rendered(self):
        HousingStatus.objects.create(
            code="inactive_test", name_ar="سكن معطل", is_active=False
        )
        self._login()
        response = self.client.get(self.review_url)
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "سكن معطل")
