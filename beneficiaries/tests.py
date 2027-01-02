import os
from datetime import date, datetime, timedelta
from io import StringIO
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .middleware import SESSION_EXPIRED_MESSAGE
from .models import (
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
from .services import (
    approve_update_request,
    build_request_diff,
    reject_update_request,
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


@override_settings(DEBUG=True)
class SeedDemoDataCommandTests(TestCase):
    """Tests for seed_demo_data management command (failure-first and idempotency)."""

    @override_settings(DEBUG=False)
    def test_tc_f48_seed_command_refused_in_production(self):
        with self.assertRaises(CommandError) as ctx:
            call_command("seed_demo_data", stdout=StringIO())
        self.assertIn("DJANGO_DEBUG=False", str(ctx.exception))
        self.assertEqual(Family.objects.count(), 0)
        self.assertEqual(FamilyMember.objects.count(), 0)
        self.assertEqual(UpdateRequest.objects.count(), 0)
        self.assertEqual(UpdateRequestMember.objects.count(), 0)

    @override_settings(DEBUG=False)
    def test_tc_s37_create_initial_admin_works_in_production(self):
        env = {
            "ADMIN_USERNAME": "prod_admin",
            "ADMIN_PASSWORD": "ProdAdminPassword123!",
            "ADMIN_EMAIL": "admin@example.com",
        }
        with patch.dict(os.environ, env, clear=False):
            call_command("create_initial_admin", stdout=StringIO())
        admin_user = get_user_model().objects.get(username="prod_admin")
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)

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


class ReviewSubmitTests(TestCase):
    """Comprehensive failure-first and success tests for /review/ POST submission."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.gender_female = Gender.objects.get(code="female")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.marital_single = MaritalStatus.objects.get(code="single")
        self.marital_widowed = MaritalStatus.objects.get(code="widowed")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.housing_rented = HousingStatus.objects.get(code="rented")
        self.special_disability = SpecialCaseType.objects.get(code="disability")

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
        FamilyMember.objects.create(
            family=self.family,
            national_id="300000001",
            full_name="يوسف أحمد محمد",
            is_child=True,
            birth_date=date(2016, 5, 10),
        )
        self.review_url = reverse("review")
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def _base_payload(self, **overrides):
        data = {
            "head_full_name": "أحمد محمد حسن خليل",
            "head_gender": str(self.gender_male.id),
            "head_birth_date": "1980-01-01",
            "marital_status": str(self.marital_married.id),
            "mobile_1": "0591000001",
            "mobile_2": "",
            "family_size": "4",
            "male_children_count": "1",
            "female_children_count": "1",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "200000001",
            "spouse_full_name": "فاطمة علي محمود",
            "member_count": "0",
        }
        data.update(overrides)
        return data

    def test_tc_f07_head_national_id_tampering_ignored(self):
        payload = self._base_payload(head_national_id="999999999")
        response = self.client.post(self.review_url, payload)
        self.assertRedirects(response, self.review_url)
        self.family.refresh_from_db()
        self.assertEqual(self.family.head_national_id, "100000001")

    def test_tc_f08_to_f11_required_mobile_size_and_inactive_lookup_fail(self):
        inactive_housing = HousingStatus.objects.create(
            code="disabled_h", name_ar="معطل", is_active=False
        )
        payload = self._base_payload(
            head_full_name="",
            mobile_1="0691000001",
            mobile_2="12345",
            family_size="0",
            housing_status=str(inactive_housing.id),
        )
        response = self.client.post(self.review_url, payload)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    def test_tc_f12_to_f16_spouse_and_head_conditional_failures(self):
        # Married without spouse fields + head_is_martyr + spouse martyr+injured
        payload = self._base_payload(
            head_is_martyr="on",
            head_is_injured="on",
            head_injury_date="",
            head_is_special_case="on",
            head_special_case_type="",
            spouse_national_id="",
            spouse_full_name="",
            spouse_is_martyr="on",
            spouse_is_injured="on",
            spouse_martyrdom_date=(date.today() + timedelta(days=2)).isoformat(),
        )
        response = self.client.post(self.review_url, payload)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())
        self.assertContains(response, "خيار شهيد غير مدعوم لرب الأسرة")

    def test_tc_f17_to_f22_member_validation_failures(self):
        # Member 0: no status + bad national_id; Member 1: martyr + child > 15 + duplicate ID
        payload = self._base_payload(
            member_count="3",
            member_0_full_name="",
            member_0_national_id="123",
            member_0_gender=str(self.gender_male.id),
            member_1_full_name="عضو ثاني",
            member_1_national_id="300000010",
            member_1_gender=str(self.gender_male.id),
            member_1_is_martyr="on",
            member_1_is_child="on",
            member_1_birth_date="2005-01-01",
            member_1_martyrdom_date="2024-01-01",
            member_2_full_name="عضو مكرر",
            member_2_national_id="300000010",
            member_2_gender=str(self.gender_male.id),
            member_2_is_orphan="on",
            member_2_birth_date=(date.today() + timedelta(days=1)).isoformat(),
        )
        response = self.client.post(self.review_url, payload)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())
        self.assertContains(response, "هذا الفرد عمره أكبر من 15 سنة، فلا يُختار له طفل.")
        self.assertContains(response, "مكتوب في بطاقة فرد أخرى")

    def test_tc_f23_approved_request_cannot_be_modified(self):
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
        response = self.client.post(
            self.review_url,
            self._base_payload(head_full_name="محاولة تعديل"),
        )
        self.assertEqual(response.status_code, 403)
        req = UpdateRequest.objects.get(family=self.family)
        self.assertEqual(req.head_full_name, self.family.head_full_name)

    def test_tc_f11_f14_f25_injured_without_injury_type_fails(self):
        injury_amputation = InjuryType.objects.get(code="amputation")

        # Head injured without injury_type -> fails
        payload1 = self._base_payload(
            head_is_injured="on",
            head_injury_date="2024-01-10",
            head_injury_type="",
        )
        res1 = self.client.post(self.review_url, payload1)
        self.assertEqual(res1.status_code, 200)
        self.assertContains(res1, "اختر نوع إصابة رب الأسرة من القائمة.")

        # Member injured without injury_type -> fails
        payload2 = self._base_payload(
            member_count="1",
            member_0_full_name="علي أحمد",
            member_0_national_id="300000099",
            member_0_gender=str(self.gender_male.id),
            member_0_is_injured="on",
            member_0_injury_date="2024-01-10",
            member_0_injury_type="",
        )
        res2 = self.client.post(self.review_url, payload2)
        self.assertEqual(res2.status_code, 200)
        self.assertContains(res2, "اختر نوع الإصابة من القائمة.")

    def test_tc_s10_injured_with_type_and_notes_saves_successfully(self):
        injury_amputation = InjuryType.objects.get(code="amputation")
        injury_burns = InjuryType.objects.get(code="burns")

        payload = self._base_payload(
            head_is_injured="on",
            head_injury_date="2024-01-10",
            head_injury_type=str(injury_amputation.id),
            head_injury_notes="ملاحظة إصابة رب الأسرة",
            spouse_is_injured="on",
            spouse_injury_date="2024-02-15",
            spouse_injury_type=str(injury_burns.id),
            spouse_injury_notes="ملاحظة إصابة الزوجة",
            member_count="1",
            member_0_full_name="علي أحمد",
            member_0_national_id="300000099",
            member_0_gender=str(self.gender_male.id),
            member_0_is_injured="on",
            member_0_injury_date="2024-03-20",
            member_0_injury_type=str(injury_amputation.id),
            member_0_injury_notes="ملاحظة إصابة الفرد",
        )
        response = self.client.post(self.review_url, payload)
        self.assertRedirects(response, self.review_url)

        req = UpdateRequest.objects.get(family=self.family)
        self.assertTrue(req.head_is_injured)
        self.assertEqual(req.head_injury_type, injury_amputation)
        self.assertEqual(req.head_injury_notes, "ملاحظة إصابة رب الأسرة")
        self.assertTrue(req.spouse_is_injured)
        self.assertEqual(req.spouse_injury_type, injury_burns)
        self.assertEqual(req.spouse_injury_notes, "ملاحظة إصابة الزوجة")

        member = req.members.get(national_id="300000099")
        self.assertTrue(member.is_injured)
        self.assertEqual(member.injury_type, injury_amputation)
        self.assertEqual(member.injury_notes, "ملاحظة إصابة الفرد")
        payload = self._base_payload(
            marital_status=str(self.marital_single.id),
            spouse_national_id="",
            spouse_full_name="",
        )
        response = self.client.post(self.review_url, payload)
        self.assertRedirects(response, self.review_url)
        req = UpdateRequest.objects.get(family=self.family)
        self.assertEqual(req.status, UpdateRequest.Status.PENDING)
        self.assertIsNone(req.spouse_national_id)

    def test_tc_s04_widowed_martyr_spouse_saves(self):
        payload = self._base_payload(
            marital_status=str(self.marital_widowed.id),
            spouse_is_martyr="on",
            spouse_martyrdom_date="2023-11-05",
        )
        response = self.client.post(self.review_url, payload)
        self.assertRedirects(response, self.review_url)
        req = UpdateRequest.objects.get(family=self.family)
        self.assertTrue(req.spouse_is_martyr)
        self.assertEqual(req.spouse_martyrdom_date, date(2023, 11, 5))

    def test_tc_s05_s06_s07_and_f24_staging_save_and_reedit_preserves_original(self):
        # First save with combined member statuses
        payload = self._base_payload(
            head_full_name="أحمد المعدل أولاً",
            family_size="5",
            housing_status=str(self.housing_rented.id),
            member_count="1",
            member_0_full_name="مريم أحمد محمد",
            member_0_national_id="300000002",
            member_0_gender=str(self.gender_male.id),
            member_0_is_orphan="on",
            member_0_is_child="on",
            member_0_birth_date="2018-08-22",
        )
        res1 = self.client.post(self.review_url, payload, follow=True)
        self.assertEqual(res1.status_code, 200)
        self.assertContains(res1, "تم حفظ التعديلات وإرسال الطلب للمراجعة بنجاح")

        req = UpdateRequest.objects.get(family=self.family)
        self.assertEqual(req.status, UpdateRequest.Status.PENDING)
        self.assertEqual(req.members.count(), 1)

        # Re-edit while pending: add second member & update notes
        payload2 = self._base_payload(
            head_full_name="أحمد المعدل ثانياً",
            family_size="6",
            housing_status=str(self.housing_rented.id),
            member_count="2",
            member_0_full_name="مريم أحمد محمد",
            member_0_national_id="300000002",
            member_0_gender=str(self.gender_male.id),
            member_0_is_orphan="on",
            member_0_is_child="on",
            member_0_birth_date="2018-08-22",
            member_1_full_name="كريم أحمد محمد",
            member_1_national_id="300000003",
            member_1_gender=str(self.gender_male.id),
            member_1_is_special_case="on",
            member_1_special_case_type=str(self.special_disability.id),
            member_1_special_case_notes="ملاحظة تجريبية",
        )
        res2 = self.client.post(self.review_url, payload2)
        self.assertRedirects(res2, self.review_url)

        req.refresh_from_db()
        self.assertEqual(req.head_full_name, "أحمد المعدل ثانياً")
        self.assertEqual(req.status, UpdateRequest.Status.PENDING)
        self.assertEqual(req.members.count(), 2)

        # TC-F24: Original Family and FamilyMember must remain completely unchanged
        self.family.refresh_from_db()
        self.assertEqual(self.family.head_full_name, "أحمد محمد حسن خليل")
        self.assertEqual(self.family.family_size, 4)
        self.assertEqual(self.family.members.count(), 1)
        self.assertEqual(self.family.members.first().national_id, "300000001")


class AdminAuthAndInitialAdminTests(TestCase):
    """Tests for TASK-07: admin login/logout, session isolation, and create_initial_admin."""

    def setUp(self):
        self.client = Client()
        self.login_url = reverse("dashboard_login")
        self.logout_url = reverse("dashboard_logout")
        self.dashboard_url = reverse("dashboard_home")
        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username="admin_staff",
            password="StrongAdminPassword123!",
            is_staff=True,
        )
        self.non_staff_user = User.objects.create_user(
            username="regular_user",
            password="RegularUserPass123!",
            is_staff=False,
        )

    # --- Failure cases first ---

    def test_create_initial_admin_fails_without_env_vars(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(CommandError):
                call_command("create_initial_admin")

    def test_tc_f26_unauthenticated_and_beneficiary_redirected_from_dashboard(self):
        # Unauthenticated user
        response = self.client.get(self.dashboard_url)
        self.assertRedirects(
            response,
            f"{self.login_url}?next={self.dashboard_url}",
            fetch_redirect_response=False,
        )

        # Beneficiary session only
        session = self.client.session
        session["beneficiary_family_id"] = 999
        session.save()
        response_beneficiary = self.client.get(self.dashboard_url)
        self.assertRedirects(
            response_beneficiary,
            f"{self.login_url}?next={self.dashboard_url}",
            fetch_redirect_response=False,
        )

    def test_tc_f26_non_staff_user_gets_403_on_dashboard(self):
        self.client.force_login(self.non_staff_user)
        response = self.client.get(self.dashboard_url)
        self.assertEqual(response.status_code, 403)

    def test_tc_f27_wrong_credentials_or_non_staff_login_rejected(self):
        # Wrong password
        res_wrong = self.client.post(
            self.login_url,
            {"username": "admin_staff", "password": "wrong-password"},
        )
        self.assertEqual(res_wrong.status_code, 200)
        self.assertContains(res_wrong, "اسم المستخدم أو كلمة المرور غير صحيحة")
        self.assertFalse(res_wrong.wsgi_request.user.is_authenticated)

        # Non-staff user cannot log in via dashboard login
        res_non_staff = self.client.post(
            self.login_url,
            {"username": "regular_user", "password": "RegularUserPass123!"},
        )
        self.assertEqual(res_non_staff.status_code, 200)
        self.assertContains(res_non_staff, "اسم المستخدم أو كلمة المرور غير صحيحة")
        self.assertFalse(res_non_staff.wsgi_request.user.is_authenticated)

    # --- Success cases ---

    def test_create_initial_admin_idempotent(self):
        User = get_user_model()
        env = {
            "ADMIN_USERNAME": "initial_admin",
            "ADMIN_PASSWORD": "InitialSecurePassword123!",
            "ADMIN_EMAIL": "admin@example.com",
        }
        with patch.dict(os.environ, env, clear=False):
            call_command("create_initial_admin", stdout=StringIO())
            call_command("create_initial_admin", stdout=StringIO())

        admin_user = User.objects.get(username="initial_admin")
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(admin_user.check_password("InitialSecurePassword123!"))
        self.assertEqual(User.objects.filter(username="initial_admin").count(), 1)

    def test_tc_s11_staff_login_access_dashboard_and_logout(self):
        # Login page renders RTL Arabic
        get_res = self.client.get(self.login_url)
        self.assertEqual(get_res.status_code, 200)
        self.assertContains(get_res, 'dir="rtl"')

        # Login succeeds and clears any beneficiary session key
        session = self.client.session
        session["beneficiary_family_id"] = 123
        session.save()

        post_res = self.client.post(
            self.login_url,
            {"username": "admin_staff", "password": "StrongAdminPassword123!"},
        )
        self.assertRedirects(post_res, self.dashboard_url)
        self.assertNotIn("beneficiary_family_id", self.client.session)

        # Dashboard accessible
        dash_res = self.client.get(self.dashboard_url)
        self.assertEqual(dash_res.status_code, 200)
        self.assertContains(dash_res, "لوحة تحكم المسؤول")
        self.assertContains(dash_res, "admin_staff")

        # Logout clears auth session
        logout_res = self.client.post(self.logout_url)
        self.assertRedirects(logout_res, self.login_url)

        after_logout = self.client.get(self.dashboard_url)
        self.assertRedirects(
            after_logout,
            f"{self.login_url}?next={self.dashboard_url}",
            fetch_redirect_response=False,
        )


class DashboardTableFilterSearchTests(TestCase):
    """Tests for TASK-08: dashboard table columns, 50-row pagination, filters, and live search."""

    def setUp(self):
        self.client = Client()
        self.dashboard_url = reverse("dashboard_home")
        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username="dashboard_admin",
            password="StrongAdminPassword123!",
            is_staff=True,
        )
        self.regular_user = User.objects.create_user(
            username="non_staff_viewer",
            password="UserPass123!",
            is_staff=False,
        )

        self.gender_male = Gender.objects.get(code="male")
        self.gender_female = Gender.objects.get(code="female")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.marital_single = MaritalStatus.objects.get(code="single")
        self.marital_widowed = MaritalStatus.objects.get(code="widowed")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.housing_rented = HousingStatus.objects.get(code="rented")

    # --- Failure cases first ---

    def test_tc_f26_partial_live_search_requires_staff(self):
        # Unauthenticated partial request redirects to dashboard login
        res_anon = self.client.get(
            f"{self.dashboard_url}?partial=1&q=100",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res_anon.status_code, 302)
        self.assertIn(reverse("dashboard_login"), res_anon.url)

        # Authenticated non-staff user gets 403
        self.client.force_login(self.regular_user)
        res_non_staff = self.client.get(
            f"{self.dashboard_url}?partial=1&q=100",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res_non_staff.status_code, 403)

    # --- Success cases ---

    def test_tc_s12_table_columns_and_50_per_page_pagination(self):
        # Create 55 families to verify 50/page pagination
        families = []
        for idx in range(1, 56):
            is_single = idx == 1
            families.append(
                Family(
                    head_national_id=f"400000{idx:03d}",
                    head_full_name=f"رب أسرة {idx}",
                    head_gender=self.gender_female if is_single else self.gender_male,
                    marital_status=self.marital_single if is_single else self.marital_married,
                    mobile_1=f"0591000{idx:03d}",
                    family_size=3,
                    housing_status=self.housing_rented if is_single else self.housing_tent,
                    spouse_national_id=None if is_single else f"500000{idx:03d}",
                    spouse_full_name="" if is_single else f"زوجة {idx}",
                )
            )
        Family.objects.bulk_create(families)

        # Set statuses on two records
        first_family = Family.objects.get(head_national_id="400000001")
        second_family = Family.objects.get(head_national_id="400000002")
        UpdateRequest.objects.create(
            family=first_family,
            status=UpdateRequest.Status.PENDING,
            head_full_name=first_family.head_full_name,
            head_gender=first_family.head_gender,
            marital_status=first_family.marital_status,
            mobile_1=first_family.mobile_1,
            family_size=first_family.family_size,
            housing_status=first_family.housing_status,
        )
        UpdateRequest.objects.create(
            family=second_family,
            status=UpdateRequest.Status.APPROVED,
            head_full_name=second_family.head_full_name,
            head_gender=second_family.head_gender,
            marital_status=second_family.marital_status,
            mobile_1=second_family.mobile_1,
            family_size=second_family.family_size,
            housing_status=second_family.housing_status,
            spouse_national_id=second_family.spouse_national_id,
            spouse_full_name=second_family.spouse_full_name,
        )

        self.client.force_login(self.staff_user)

        page1 = self.client.get(self.dashboard_url)
        self.assertEqual(page1.status_code, 200)
        self.assertEqual(len(page1.context["rows"]), 50)
        self.assertEqual(page1.context["total_count"], 55)
        self.assertContains(page1, "رقم الهوية")
        self.assertContains(page1, "حالة الطلب")
        self.assertContains(page1, "معاينة")
        self.assertContains(page1, "قيد المراجعة")
        self.assertContains(page1, "تم قبوله")
        self.assertContains(page1, "لم يقدم بعد")
        # Single head row should show "-" for spouse columns
        self.assertEqual(page1.context["rows"][0]["spouse_national_id_display"], "-")
        self.assertEqual(page1.context["rows"][0]["spouse_full_name_display"], "-")

        page2 = self.client.get(f"{self.dashboard_url}?page=2")
        self.assertEqual(page2.status_code, 200)
        self.assertEqual(len(page2.context["rows"]), 5)
        self.assertContains(page2, "400000055")

    def test_tc_s13_live_search_head_and_spouse_by_id_and_name(self):
        # Create 51 records so target record sits on page 2 when unfiltered
        for idx in range(1, 52):
            Family.objects.create(
                head_national_id=f"600000{idx:03d}",
                head_full_name="خالد سمير" if idx < 51 else "عمر طارق النجار",
                head_gender=self.gender_male,
                marital_status=self.marital_married,
                mobile_1=f"0592000{idx:03d}",
                family_size=4,
                housing_status=self.housing_tent,
                spouse_national_id=f"700000{idx:03d}",
                spouse_full_name="سعاد محمود" if idx < 51 else "فاطمة يوسف الشامي",
            )

        self.client.force_login(self.staff_user)

        # Search by head_national_id prefix (startswith) from page 2
        res_head_id = self.client.get(
            f"{self.dashboard_url}?q=600000051&partial=1",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res_head_id.status_code, 200)
        self.assertEqual(res_head_id.context["total_count"], 1)
        self.assertContains(res_head_id, "عمر طارق النجار")

        # Search by spouse_national_id prefix (startswith)
        res_spouse_id = self.client.get(
            f"{self.dashboard_url}?q=700000051&partial=1",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res_spouse_id.status_code, 200)
        self.assertEqual(res_spouse_id.context["total_count"], 1)
        self.assertContains(res_spouse_id, "فاطمة يوسف الشامي")

        # Search by head_full_name partial (icontains)
        res_head_name = self.client.get(
            f"{self.dashboard_url}?q=طارق&partial=1",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res_head_name.status_code, 200)
        self.assertEqual(res_head_name.context["total_count"], 1)

        # Search by spouse_full_name partial (icontains)
        res_spouse_name = self.client.get(
            f"{self.dashboard_url}?q=الشامي&partial=1",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res_spouse_name.status_code, 200)
        self.assertEqual(res_spouse_name.context["total_count"], 1)

    def test_tc_s14_filters_alone_and_combined_with_search(self):
        f1 = Family.objects.create(
            head_national_id="800000001",
            head_full_name="ياسر علي",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0593000001",
            family_size=5,
            housing_status=self.housing_tent,
            spouse_national_id="810000001",
            spouse_full_name="هدى علي",
        )
        f2 = Family.objects.create(
            head_national_id="800000002",
            head_full_name="ياسر حسن",
            head_gender=self.gender_female,
            marital_status=self.marital_widowed,
            mobile_1="0593000002",
            family_size=3,
            housing_status=self.housing_rented,
            spouse_national_id="810000002",
            spouse_full_name="رامي حسن",
            spouse_is_martyr=True,
        )
        UpdateRequest.objects.create(
            family=f2,
            status=UpdateRequest.Status.PENDING,
            head_full_name=f2.head_full_name,
            head_gender=f2.head_gender,
            marital_status=f2.marital_status,
            mobile_1=f2.mobile_1,
            family_size=f2.family_size,
            housing_status=f2.housing_status,
            spouse_national_id=f2.spouse_national_id,
            spouse_full_name=f2.spouse_full_name,
            spouse_is_martyr=True,
        )

        self.client.force_login(self.staff_user)

        # Filter by request_status=not_submitted
        res_not_sub = self.client.get(f"{self.dashboard_url}?request_status=not_submitted")
        self.assertEqual(res_not_sub.context["total_count"], 1)
        self.assertContains(res_not_sub, "800000001")

        # Filter by request_status=pending + marital_status + housing_status + search q
        res_combined = self.client.get(
            f"{self.dashboard_url}?q=ياسر&request_status=pending"
            f"&marital_status={self.marital_widowed.id}"
            f"&housing_status={self.housing_rented.id}"
        )
        self.assertEqual(res_combined.status_code, 200)
        self.assertEqual(res_combined.context["total_count"], 1)
        self.assertContains(res_combined, "800000002")
        self.assertNotContains(res_combined, "800000001")


class DashboardFamilyModalCrudTests(TestCase):
    """Tests for TASK-09: family preview modal API, basic data update, and cascade delete."""

    def setUp(self):
        self.client = Client()
        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username="modal_admin",
            password="StrongAdminPassword123!",
            is_staff=True,
        )
        self.regular_user = User.objects.create_user(
            username="modal_non_staff",
            password="UserPass123!",
            is_staff=False,
        )

        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.marital_widowed = MaritalStatus.objects.get(code="widowed")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.injury_burns = InjuryType.objects.get(code="burns")

        self.family = Family.objects.create(
            head_national_id="900000001",
            head_full_name="محمود سالم الجمل",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0594000001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="910000001",
            spouse_full_name="ليلى حسن",
        )
        self.other_family = Family.objects.create(
            head_national_id="900000002",
            head_full_name="خليل ناصر",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0594000002",
            family_size=2,
            housing_status=self.housing_tent,
            spouse_national_id="910000002",
            spouse_full_name="منى ناصر",
        )
        self.member = FamilyMember.objects.create(
            family=self.family,
            national_id="920000001",
            full_name="سامي محمود الجمل",
            is_injured=True,
            injury_date=date(2024, 3, 10),
            injury_type=self.injury_burns,
            injury_notes="إصابة يد",
        )
        self.update_request = UpdateRequest.objects.create(
            family=self.family,
            status=UpdateRequest.Status.PENDING,
            head_full_name=self.family.head_full_name,
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1=self.family.mobile_1,
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id=self.family.spouse_national_id,
            spouse_full_name=self.family.spouse_full_name,
        )
        self.req_member = UpdateRequestMember.objects.create(
            update_request=self.update_request,
            national_id="920000001",
            full_name="سامي محمود الجمل",
            is_injured=True,
            injury_date=date(2024, 3, 10),
            injury_type=self.injury_burns,
        )

        self.detail_url = reverse("dashboard_family_detail", args=[self.family.id])
        self.update_url = reverse("dashboard_family_update", args=[self.family.id])
        self.delete_url = reverse("dashboard_family_delete", args=[self.family.id])

    def _valid_update_payload(self, **overrides):
        data = {
            "head_national_id": self.family.head_national_id,
            "head_full_name": self.family.head_full_name,
            "head_gender": str(self.gender_male.id),
            "marital_status": str(self.marital_married.id),
            "mobile_1": self.family.mobile_1,
            "mobile_2": "",
            "family_size": "4",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": self.family.spouse_national_id,
            "spouse_full_name": self.family.spouse_full_name,
        }
        data.update(overrides)
        return data

    # --- Failure cases first ---

    def test_tc_f26_modal_endpoints_require_staff(self):
        # Anonymous redirected
        res_anon = self.client.get(self.detail_url)
        self.assertEqual(res_anon.status_code, 302)

        # Non-staff forbidden
        self.client.force_login(self.regular_user)
        self.assertEqual(self.client.get(self.detail_url).status_code, 403)
        self.assertEqual(
            self.client.post(self.update_url, self._valid_update_payload()).status_code,
            403,
        )
        self.assertEqual(self.client.post(self.delete_url).status_code, 403)

    def test_tc_f28_duplicate_or_invalid_id_or_mobile_rejected(self):
        self.client.force_login(self.staff_user)

        # Duplicate head_national_id
        res_dup = self.client.post(
            self.update_url,
            self._valid_update_payload(head_national_id=self.other_family.head_national_id),
        )
        self.assertEqual(res_dup.status_code, 400)
        self.assertIn("مسجل بالفعل", res_dup.json()["errors"][0])

        # Invalid head_national_id length and invalid mobile_1
        res_invalid = self.client.post(
            self.update_url,
            self._valid_update_payload(head_national_id="12345", mobile_1="0612345678"),
        )
        self.assertEqual(res_invalid.status_code, 400)
        errors_text = " ".join(res_invalid.json()["errors"])
        self.assertIn("9 أرقام", errors_text)
        self.assertIn("05", errors_text)

        self.family.refresh_from_db()
        self.assertEqual(self.family.head_national_id, "900000001")

    def test_tc_f29_invalid_spouse_national_id_rejected_in_admin(self):
        # Amendment 3 (TASK-20): spouse fields are optional in the admin dashboard,
        # but a spouse national ID that is entered must still be 9 digits.
        self.client.force_login(self.staff_user)
        res = self.client.post(
            self.update_url,
            self._valid_update_payload(
                marital_status=str(self.marital_widowed.id),
                spouse_national_id="12345",
                spouse_full_name="",
            ),
        )
        self.assertEqual(res.status_code, 400)
        errors_text = " ".join(res.json()["errors"])
        self.assertIn("رقم هوية الزوج/الزوجة", errors_text)
        self.assertNotIn("حقل اسم الزوج/الزوجة إجباري", errors_text)

    def test_tc_f30_update_and_delete_require_csrf_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.staff_user)

        res_update = csrf_client.post(self.update_url, self._valid_update_payload())
        self.assertEqual(res_update.status_code, 403)

        res_delete = csrf_client.post(self.delete_url)
        self.assertEqual(res_delete.status_code, 403)
        self.assertTrue(Family.objects.filter(id=self.family.id).exists())

    # --- Success cases ---

    def test_tc_s15_preview_detail_returns_family_and_readonly_members(self):
        self.client.force_login(self.staff_user)
        res = self.client.get(self.detail_url)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["family"]["head_national_id"], "900000001")
        self.assertEqual(data["family"]["request_status_code"], "pending")
        self.assertEqual(len(data["family"]["members"]), 1)
        self.assertEqual(data["family"]["members"][0]["national_id"], "920000001")
        self.assertEqual(data["family"]["members"][0]["injury_type_name"], "حروق")

    def test_tc_s16_admin_updates_family_enables_beneficiary_login_preserves_status(self):
        self.client.force_login(self.staff_user)
        res = self.client.post(
            self.update_url,
            self._valid_update_payload(
                head_national_id="900000099",
                mobile_1="0594009876",
                head_full_name="محمود سالم المعدل",
            ),
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["ok"])

        self.family.refresh_from_db()
        self.assertEqual(self.family.head_national_id, "900000099")
        self.assertEqual(self.family.mobile_1, "0594009876")
        self.assertEqual(self.family.head_full_name, "محمود سالم المعدل")

        # UpdateRequest status must remain untouched
        self.update_request.refresh_from_db()
        self.assertEqual(self.update_request.status, UpdateRequest.Status.PENDING)

        # Beneficiary can now log in using updated head_national_id & mobile_1 last 4
        beneficiary_client = Client()
        login_res = beneficiary_client.post(
            reverse("login"),
            {"national_id": "900000099", "mobile_last4": "9876"},
        )
        self.assertRedirects(login_res, reverse("review"))

    def test_tc_s18_delete_family_cascades_all_related_records(self):
        self.client.force_login(self.staff_user)
        res = self.client.post(self.delete_url)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["ok"])

        self.assertFalse(Family.objects.filter(id=self.family.id).exists())
        self.assertFalse(FamilyMember.objects.filter(id=self.member.id).exists())
        self.assertFalse(UpdateRequest.objects.filter(id=self.update_request.id).exists())
        self.assertFalse(UpdateRequestMember.objects.filter(id=self.req_member.id).exists())


class DashboardFamilyCreateTests(TestCase):
    """Tests for TASK-10: admin create family flow and full Phase 2 Axis 1 coverage."""

    def setUp(self):
        self.client = Client()
        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username="create_admin",
            password="StrongAdminPassword123!",
            is_staff=True,
        )
        self.regular_user = User.objects.create_user(
            username="create_non_staff",
            password="UserPass123!",
            is_staff=False,
        )
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.marital_single = MaritalStatus.objects.get(code="single")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.create_url = reverse("dashboard_family_create")
        self.dashboard_url = reverse("dashboard_home")

        self.existing_family = Family.objects.create(
            head_national_id="950000001",
            head_full_name="أسرة موجودة مسبقاً",
            head_gender=self.gender_male,
            marital_status=self.marital_single,
            mobile_1="0595000001",
            family_size=1,
            housing_status=self.housing_tent,
        )

    def _valid_create_payload(self, **overrides):
        data = {
            "head_national_id": "950000002",
            "head_full_name": "سامر جمال عبد الله",
            "head_gender": str(self.gender_male.id),
            "marital_status": str(self.marital_married.id),
            "mobile_1": "0595000002",
            "mobile_2": "",
            "family_size": "5",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "960000002",
            "spouse_full_name": "أمل خالد",
        }
        data.update(overrides)
        return data

    # --- Failure cases first ---

    def test_tc_f26_create_endpoint_requires_staff(self):
        res_anon = self.client.post(self.create_url, self._valid_create_payload())
        self.assertEqual(res_anon.status_code, 302)

        self.client.force_login(self.regular_user)
        res_non_staff = self.client.post(self.create_url, self._valid_create_payload())
        self.assertEqual(res_non_staff.status_code, 403)

    def test_tc_f28_f29_create_rejects_duplicate_id_invalid_mobile_and_invalid_spouse_id(self):
        self.client.force_login(self.staff_user)

        # Duplicate head_national_id
        res_dup = self.client.post(
            self.create_url,
            self._valid_create_payload(head_national_id=self.existing_family.head_national_id),
        )
        self.assertEqual(res_dup.status_code, 400)
        self.assertIn("مسجل بالفعل", res_dup.json()["errors"][0])

        # Invalid mobile + invalid spouse national ID (spouse itself is optional in admin)
        res_invalid = self.client.post(
            self.create_url,
            self._valid_create_payload(
                mobile_1="0791234567",
                spouse_national_id="12AB",
                spouse_full_name="",
            ),
        )
        self.assertEqual(res_invalid.status_code, 400)
        errors_text = " ".join(res_invalid.json()["errors"])
        self.assertIn("05", errors_text)
        self.assertIn("رقم هوية الزوج/الزوجة", errors_text)
        self.assertFalse(Family.objects.filter(head_national_id="950000002").exists())

    def test_tc_f30_create_requires_csrf_token(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.staff_user)
        res = csrf_client.post(self.create_url, self._valid_create_payload())
        self.assertEqual(res.status_code, 403)
        self.assertFalse(Family.objects.filter(head_national_id="950000002").exists())

    # --- Success cases ---

    def test_tc_s17_create_family_saves_and_appears_in_dashboard_table(self):
        self.client.force_login(self.staff_user)

        dash_before = self.client.get(self.dashboard_url)
        self.assertContains(dash_before, "إضافة أسرة")

        res = self.client.post(self.create_url, self._valid_create_payload())
        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["family"]["head_national_id"], "950000002")
        self.assertEqual(data["family"]["request_status_code"], "not_submitted")

        created = Family.objects.get(head_national_id="950000002")
        self.assertEqual(created.head_full_name, "سامر جمال عبد الله")

        dash_after = self.client.get(self.dashboard_url)
        self.assertContains(dash_after, "950000002")
        self.assertContains(dash_after, "سامر جمال عبد الله")


class UpdateRequestTrackingAndStatusModelTests(TestCase):
    """Unit tests for UpdateRequest status choices and admin tracking fields (TASK-11)."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.staff_user = get_user_model().objects.create_user(
            username="reviewer_admin",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.family = Family.objects.create(
            head_national_id="951000001",
            head_full_name="طارق محمود صالح",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0595100001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="961000001",
            spouse_full_name="ريم حسن",
        )

    def test_invalid_update_request_status_fails_validation(self):
        req = UpdateRequest(
            family=self.family,
            head_full_name=self.family.head_full_name,
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1=self.family.mobile_1,
            family_size=self.family.family_size,
            housing_status=self.housing_tent,
            spouse_national_id=self.family.spouse_national_id,
            spouse_full_name=self.family.spouse_full_name,
            status="invalid_status",
        )
        with self.assertRaises(ValidationError):
            req.full_clean()

    def test_update_request_status_choices_include_rejected(self):
        choices = dict(UpdateRequest.Status.choices)
        self.assertEqual(choices["pending"], "قيد المراجعة")
        self.assertEqual(choices["approved"], "تم قبوله")
        self.assertEqual(choices["rejected"], "مرفوض — يرجى التعديل")
        self.assertEqual(UpdateRequest.Status.REJECTED, "rejected")

    def test_tracking_fields_on_family_and_update_request_and_set_null_on_user_delete(self):
        self.assertIsNone(self.family.last_updated_by)
        self.family.last_updated_by = self.staff_user
        self.family.save()
        self.family.refresh_from_db()
        self.assertEqual(self.family.last_updated_by, self.staff_user)

        now = timezone.now()
        req = UpdateRequest.objects.create(
            family=self.family,
            head_full_name=self.family.head_full_name,
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1=self.family.mobile_1,
            family_size=self.family.family_size,
            housing_status=self.housing_tent,
            spouse_national_id=self.family.spouse_national_id,
            spouse_full_name=self.family.spouse_full_name,
            status=UpdateRequest.Status.REJECTED,
            rejection_note="يرجى تصحيح رقم الجوال الثانوي",
            reviewed_by=self.staff_user,
            reviewed_at=now,
        )
        req.refresh_from_db()
        self.assertEqual(req.status, UpdateRequest.Status.REJECTED)
        self.assertEqual(req.get_status_display(), "مرفوض — يرجى التعديل")
        self.assertEqual(req.rejection_note, "يرجى تصحيح رقم الجوال الثانوي")
        self.assertEqual(req.reviewed_by, self.staff_user)
        self.assertEqual(req.reviewed_at, now)

        # Deleting the staff user should SET_NULL on both fields without deleting records
        self.staff_user.delete()
        self.family.refresh_from_db()
        req.refresh_from_db()
        self.assertIsNone(self.family.last_updated_by)
        self.assertIsNone(req.reviewed_by)


class DashboardRequestsListViewTests(TestCase):
    """Tests for dashboard requests view: auth, tabs, ordering, search, pagination (TASK-13)."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.staff_user = get_user_model().objects.create_user(
            username="requests_admin",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.regular_user = get_user_model().objects.create_user(
            username="regular_user_req",
            password="StrongPassword123!",
            is_staff=False,
        )
        self.requests_url = reverse("dashboard_requests")

        # Create families and requests for testing tabs and ordering
        self.f_pending_old = Family.objects.create(
            head_national_id="953000001",
            head_full_name="أحمد علي محمود",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0593000001",
            family_size=3,
            housing_status=self.housing_tent,
        )
        self.req_pending_old = UpdateRequest.objects.create(
            family=self.f_pending_old,
            head_full_name="أحمد علي محمود المعدل",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0593000001",
            family_size=3,
            housing_status=self.housing_tent,
            status=UpdateRequest.Status.PENDING,
        )

        self.f_pending_new = Family.objects.create(
            head_national_id="953000002",
            head_full_name="إبراهيم خليل",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0593000002",
            family_size=4,
            housing_status=self.housing_tent,
        )
        self.req_pending_new = UpdateRequest.objects.create(
            family=self.f_pending_new,
            head_full_name="إبراهيم خليل المعدل",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0593000002",
            family_size=4,
            housing_status=self.housing_tent,
            status=UpdateRequest.Status.PENDING,
        )

        self.f_approved = Family.objects.create(
            head_national_id="953000003",
            head_full_name="كمال حسن",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0593000003",
            family_size=5,
            housing_status=self.housing_tent,
        )
        self.req_approved = UpdateRequest.objects.create(
            family=self.f_approved,
            head_full_name="كمال حسن",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0593000003",
            family_size=5,
            housing_status=self.housing_tent,
            status=UpdateRequest.Status.APPROVED,
            reviewed_by=self.staff_user,
            reviewed_at=timezone.now(),
        )

        self.f_rejected = Family.objects.create(
            head_national_id="953000004",
            head_full_name="مصطفى سعيد",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0593000004",
            family_size=2,
            housing_status=self.housing_tent,
        )
        self.req_rejected = UpdateRequest.objects.create(
            family=self.f_rejected,
            head_full_name="مصطفى سعيد",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0593000004",
            family_size=2,
            housing_status=self.housing_tent,
            status=UpdateRequest.Status.REJECTED,
            rejection_note="بيانات ناقصة",
            reviewed_by=self.staff_user,
            reviewed_at=timezone.now(),
        )

    # --- Failure cases first ---

    def test_tc_f31_dashboard_requests_requires_staff(self):
        res_anon = self.client.get(self.requests_url)
        self.assertEqual(res_anon.status_code, 302)
        self.assertIn(reverse("dashboard_login"), res_anon.url)

        self.client.force_login(self.regular_user)
        res_non_staff = self.client.get(self.requests_url)
        self.assertEqual(res_non_staff.status_code, 403)

    # --- Success cases ---

    def test_tc_s19_requests_view_renders_tabs_counts_and_default_pending_ordering(self):
        self.client.force_login(self.staff_user)
        res = self.client.get(self.requests_url)
        self.assertEqual(res.status_code, 200)

        # Navigation bar & sub-tabs presence
        self.assertContains(res, "جدول الأسر الكلي")
        self.assertContains(res, "طلبات التعديل")
        self.assertContains(res, "قيد المراجعة")
        self.assertContains(res, "المقبولة")
        self.assertContains(res, "المرفوضة")

        # Context counters
        counts = res.context["counts"]
        self.assertEqual(counts["pending"], 2)
        self.assertEqual(counts["approved"], 1)
        self.assertEqual(counts["rejected"], 1)

        # Default tab is pending, ordered oldest first (submitted_at asc)
        reqs = list(res.context["requests"])
        self.assertEqual(len(reqs), 2)
        self.assertEqual(reqs[0].id, self.req_pending_old.id)
        self.assertEqual(reqs[1].id, self.req_pending_new.id)

    def test_tc_s19_approved_and_rejected_tabs_filtration(self):
        self.client.force_login(self.staff_user)

        res_app = self.client.get(self.requests_url, {"tab": "approved"})
        self.assertEqual(res_app.status_code, 200)
        self.assertEqual(res_app.context["active_tab"], "approved")
        self.assertEqual(len(res_app.context["requests"]), 1)
        self.assertEqual(res_app.context["requests"][0].id, self.req_approved.id)

        res_rej = self.client.get(self.requests_url, {"tab": "rejected"})
        self.assertEqual(res_rej.status_code, 200)
        self.assertEqual(res_rej.context["active_tab"], "rejected")
        self.assertEqual(len(res_rej.context["requests"]), 1)
        self.assertEqual(res_rej.context["requests"][0].id, self.req_rejected.id)

    def test_tc_s20_requests_live_search_and_ajax_response(self):
        self.client.force_login(self.staff_user)

        # Search by national ID
        res_id = self.client.get(self.requests_url, {"tab": "pending", "q": "953000001"})
        self.assertEqual(len(res_id.context["requests"]), 1)
        self.assertEqual(res_id.context["requests"][0].id, self.req_pending_old.id)

        # Search by name
        res_name = self.client.get(self.requests_url, {"tab": "pending", "q": "إبراهيم"})
        self.assertEqual(len(res_name.context["requests"]), 1)
        self.assertEqual(res_name.context["requests"][0].id, self.req_pending_new.id)

        # AJAX partial table render
        res_ajax = self.client.get(
            self.requests_url,
            {"tab": "pending", "q": "953000001"},
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res_ajax.status_code, 200)
        self.assertContains(res_ajax, "953000001")
        self.assertNotContains(res_ajax, "<!DOCTYPE html>")


class RequestProcessingServicesAndReviewRejectionTests(TestCase):
    """Tests for diff, approve, reject services and beneficiary rejection/resubmit flow (TASK-12)."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.housing_rented = HousingStatus.objects.get(code="rented")
        self.injury_burns = InjuryType.objects.get(code="burns")
        self.reviewer = get_user_model().objects.create_user(
            username="reviewer_2",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.family = Family.objects.create(
            head_national_id="952000001",
            head_full_name="خالد سمير حسن",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0595200001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="962000001",
            spouse_full_name="منى علي",
        )
        self.orig_member_1 = FamilyMember.objects.create(
            family=self.family,
            national_id="972000001",
            full_name="سعيد خالد سمير",
            is_child=True,
            birth_date=date(2018, 5, 1),
        )
        self.orig_member_removed = FamilyMember.objects.create(
            family=self.family,
            national_id="972000002",
            full_name="ليلى خالد سمير",
            is_child=True,
            birth_date=date(2020, 3, 10),
        )

        self.update_request = UpdateRequest.objects.create(
            family=self.family,
            head_full_name="خالد سمير حسن المعدل",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0595200001",
            family_size=5,
            housing_status=self.housing_rented,
            spouse_national_id="962000001",
            spouse_full_name="منى علي",
            status=UpdateRequest.Status.PENDING,
        )
        # Modified member (matches orig_member_1 by national_id)
        UpdateRequestMember.objects.create(
            update_request=self.update_request,
            national_id="972000001",
            full_name="سعيد خالد سمير",
            is_child=True,
            is_injured=True,
            birth_date=date(2018, 5, 1),
            injury_date=date(2024, 1, 15),
            injury_type=self.injury_burns,
        )
        # New member
        UpdateRequestMember.objects.create(
            update_request=self.update_request,
            national_id="972000003",
            full_name="ياسين خالد سمير",
            is_child=True,
            birth_date=date(2022, 7, 20),
        )

    # --- Failure cases first ---

    def test_tc_f33_approve_and_reject_fail_when_request_not_pending(self):
        self.update_request.status = UpdateRequest.Status.APPROVED
        self.update_request.save()
        with self.assertRaises(ValidationError):
            approve_update_request(self.update_request, self.reviewer)
        with self.assertRaises(ValidationError):
            reject_update_request(self.update_request, self.reviewer, "ملاحظة")

        self.update_request.status = UpdateRequest.Status.REJECTED
        self.update_request.save()
        with self.assertRaises(ValidationError):
            approve_update_request(self.update_request, self.reviewer)
        with self.assertRaises(ValidationError):
            reject_update_request(self.update_request, self.reviewer, "ملاحظة")

    # --- Success cases ---

    def test_tc_s21_build_request_diff_identifies_family_and_member_changes(self):
        diff = build_request_diff(self.family, self.update_request)
        self.assertTrue(diff["has_changes"])
        self.assertIn("head_full_name", diff["family_changes"])
        self.assertIn("family_size", diff["family_changes"])
        self.assertIn("housing_status", diff["family_changes"])
        self.assertEqual(diff["family_changes"]["housing_status"]["old_display"], "خيمة")
        self.assertEqual(diff["family_changes"]["housing_status"]["new_display"], "مستأجر")
        self.assertNotIn("mobile_1", diff["family_changes"])

        by_nid = {item["national_id"]: item for item in diff["member_diffs"]}
        self.assertEqual(by_nid["972000001"]["change_type"], "modified")
        self.assertIn("is_injured", by_nid["972000001"]["changed_fields"])
        self.assertEqual(by_nid["972000003"]["change_type"], "new")
        self.assertEqual([m.national_id for m in diff["removed_members"]], ["972000002"])

    def test_tc_s22_approve_update_request_migrates_data_atomically(self):
        approved = approve_update_request(self.update_request, self.reviewer)
        self.family.refresh_from_db()

        self.assertEqual(approved.status, UpdateRequest.Status.APPROVED)
        self.assertEqual(approved.reviewed_by, self.reviewer)
        self.assertIsNotNone(approved.reviewed_at)

        self.assertEqual(self.family.head_full_name, "خالد سمير حسن المعدل")
        self.assertEqual(self.family.family_size, 5)
        self.assertEqual(self.family.housing_status, self.housing_rented)
        self.assertEqual(self.family.last_updated_by, self.reviewer)

        family_nids = list(self.family.members.order_by("national_id").values_list("national_id", flat=True))
        self.assertEqual(family_nids, ["972000001", "972000003"])
        updated_m1 = self.family.members.get(national_id="972000001")
        self.assertTrue(updated_m1.is_injured)
        self.assertEqual(updated_m1.injury_type, self.injury_burns)

    def test_tc_s23_reject_update_request_preserves_draft_and_original_family(self):
        rejected = reject_update_request(
            self.update_request, self.reviewer, "  يرجى إرفاق بيانات الطفل بشكل صحيح  "
        )
        self.family.refresh_from_db()

        self.assertEqual(rejected.status, UpdateRequest.Status.REJECTED)
        self.assertEqual(rejected.rejection_note, "يرجى إرفاق بيانات الطفل بشكل صحيح")
        self.assertEqual(rejected.reviewed_by, self.reviewer)
        self.assertIsNotNone(rejected.reviewed_at)
        self.assertEqual(rejected.members.count(), 2)

        # Original family and members remain untouched
        self.assertEqual(self.family.head_full_name, "خالد سمير حسن")
        self.assertEqual(self.family.housing_status, self.housing_tent)
        self.assertIsNone(self.family.last_updated_by)
        self.assertEqual(self.family.members.count(), 2)

    def test_tc_s24_beneficiary_sees_rejection_note_and_resubmits_to_pending(self):
        reject_update_request(
            self.update_request, self.reviewer, "يرجى تصحيح عدد الأفراد"
        )
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

        get_res = self.client.get(reverse("review"))
        self.assertEqual(get_res.status_code, 200)
        self.assertContains(get_res, "مرفوض — يرجى التعديل")
        self.assertContains(get_res, "يرجى تصحيح عدد الأفراد")
        self.assertContains(get_res, 'id="rejection-note-banner"')
        self.assertContains(get_res, "خالد سمير حسن المعدل")

        post_res = self.client.post(
            reverse("review"),
            {
                "head_full_name": "خالد سمير حسن بعد التصحيح",
                "head_gender": str(self.gender_male.id),
                "head_birth_date": "1980-01-01",
                "marital_status": str(self.marital_married.id),
                "mobile_1": "0595200001",
                "mobile_2": "",
                "family_size": "4",
                "male_children_count": "1",
                "female_children_count": "1",
                "housing_status": str(self.housing_rented.id),
                "spouse_national_id": "962000001",
                "spouse_full_name": "منى علي",
                "member_count": "0",
            },
        )
        self.assertRedirects(post_res, reverse("review"))

        self.update_request.refresh_from_db()
        self.assertEqual(self.update_request.status, UpdateRequest.Status.PENDING)
        self.assertEqual(self.update_request.rejection_note, "")
        self.assertIsNone(self.update_request.reviewed_by)
        self.assertIsNone(self.update_request.reviewed_at)
        self.assertEqual(self.update_request.head_full_name, "خالد سمير حسن بعد التصحيح")


class DashboardRequestReviewModalEndpointsTests(TestCase):
    """Integration tests for request detail/diff, approve, reject endpoints, and Axis 1 linking (TASK-14)."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.housing_rented = HousingStatus.objects.get(code="rented")
        self.staff_user = get_user_model().objects.create_user(
            username="modal_reviewer",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.regular_user = get_user_model().objects.create_user(
            username="modal_regular",
            password="StrongPassword123!",
            is_staff=False,
        )
        self.family = Family.objects.create(
            head_national_id="954000001",
            head_full_name="سمير يوسف علي",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0594000001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="964000001",
            spouse_full_name="هالة محمد",
        )
        self.orig_member = FamilyMember.objects.create(
            family=self.family,
            national_id="974000001",
            full_name="عمر سمير يوسف",
            is_child=True,
            birth_date=date(2019, 4, 1),
        )
        self.update_request = UpdateRequest.objects.create(
            family=self.family,
            head_full_name="سمير يوسف علي المعدل",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0594000001",
            family_size=5,
            housing_status=self.housing_rented,
            spouse_national_id="964000001",
            spouse_full_name="هالة محمد",
            status=UpdateRequest.Status.PENDING,
        )
        UpdateRequestMember.objects.create(
            update_request=self.update_request,
            national_id="974000001",
            full_name="عمر سمير يوسف",
            is_child=True,
            is_orphan=True,
            birth_date=date(2019, 4, 1),
        )
        UpdateRequestMember.objects.create(
            update_request=self.update_request,
            national_id="974000002",
            full_name="نور سمير يوسف",
            is_child=True,
            birth_date=date(2022, 1, 15),
        )

        self.detail_url = reverse(
            "dashboard_request_detail", kwargs={"request_id": self.update_request.id}
        )
        self.approve_url = reverse(
            "dashboard_request_approve", kwargs={"request_id": self.update_request.id}
        )
        self.reject_url = reverse(
            "dashboard_request_reject", kwargs={"request_id": self.update_request.id}
        )

    # --- Failure cases first ---

    def test_tc_f31_request_endpoints_require_staff(self):
        for url, method in [
            (self.detail_url, "get"),
            (self.approve_url, "post"),
            (self.reject_url, "post"),
        ]:
            res_anon = getattr(self.client, method)(url)
            self.assertEqual(res_anon.status_code, 302)
            self.assertIn(reverse("dashboard_login"), res_anon.url)

        self.client.force_login(self.regular_user)
        for url, method in [
            (self.detail_url, "get"),
            (self.approve_url, "post"),
            (self.reject_url, "post"),
        ]:
            res_non_staff = getattr(self.client, method)(url)
            self.assertEqual(res_non_staff.status_code, 403)

    def test_tc_f32_non_existent_request_returns_404(self):
        self.client.force_login(self.staff_user)
        invalid_id = 999999
        self.assertEqual(
            self.client.get(
                reverse("dashboard_request_detail", kwargs={"request_id": invalid_id})
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("dashboard_request_approve", kwargs={"request_id": invalid_id})
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.post(
                reverse("dashboard_request_reject", kwargs={"request_id": invalid_id})
            ).status_code,
            404,
        )

    def test_tc_f33_approve_and_reject_non_pending_return_400(self):
        self.client.force_login(self.staff_user)
        self.update_request.status = UpdateRequest.Status.APPROVED
        self.update_request.save()

        res_app = self.client.post(self.approve_url)
        self.assertEqual(res_app.status_code, 400)
        self.assertFalse(res_app.json()["ok"])

        res_rej = self.client.post(self.reject_url, {"rejection_note": "ملاحظة"})
        self.assertEqual(res_rej.status_code, 400)
        self.assertFalse(res_rej.json()["ok"])

    # --- Success cases ---

    def test_tc_s21_request_detail_returns_diff_and_can_review_flag(self):
        self.client.force_login(self.staff_user)
        res = self.client.get(self.detail_url)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["ok"])

        req_data = data["request"]
        self.assertTrue(req_data["can_review"])
        self.assertEqual(req_data["head_national_id"], "954000001")

        diff = req_data["diff"]
        self.assertTrue(diff["has_changes"])
        self.assertIn("head_full_name", diff["family_changes"])
        self.assertIn("housing_status", diff["family_changes"])
        self.assertEqual(diff["family_changes"]["housing_status"]["old_display"], "خيمة")
        self.assertEqual(diff["family_changes"]["housing_status"]["new_display"], "مستأجر")

        m_by_nid = {m["national_id"]: m for m in diff["member_diffs"]}
        self.assertEqual(m_by_nid["974000001"]["change_type"], "modified")
        self.assertEqual(m_by_nid["974000002"]["change_type"], "new")

    def test_tc_s22_approve_endpoint_migrates_data_and_records_reviewer(self):
        self.client.force_login(self.staff_user)
        res = self.client.post(self.approve_url)
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["ok"])

        self.update_request.refresh_from_db()
        self.family.refresh_from_db()
        self.assertEqual(self.update_request.status, UpdateRequest.Status.APPROVED)
        self.assertEqual(self.update_request.reviewed_by, self.staff_user)
        self.assertIsNotNone(self.update_request.reviewed_at)

        self.assertEqual(self.family.head_full_name, "سمير يوسف علي المعدل")
        self.assertEqual(self.family.family_size, 5)
        self.assertEqual(self.family.housing_status, self.housing_rented)
        self.assertEqual(self.family.last_updated_by, self.staff_user)
        self.assertEqual(self.family.members.count(), 2)

        # Now detail endpoint shows can_review=False
        detail_res = self.client.get(self.detail_url)
        self.assertFalse(detail_res.json()["request"]["can_review"])
        self.assertEqual(detail_res.json()["request"]["reviewed_by"], self.staff_user.username)

    def test_tc_s23_reject_endpoint_saves_note_and_preserves_family(self):
        self.client.force_login(self.staff_user)
        res = self.client.post(
            self.reject_url, {"rejection_note": "يرجى التأكد من عدد الأفراد"}
        )
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["ok"])

        self.update_request.refresh_from_db()
        self.family.refresh_from_db()
        self.assertEqual(self.update_request.status, UpdateRequest.Status.REJECTED)
        self.assertEqual(
            self.update_request.rejection_note, "يرجى التأكد من عدد الأفراد"
        )
        self.assertEqual(self.update_request.reviewed_by, self.staff_user)
        self.assertIsNotNone(self.update_request.reviewed_at)

        # Original family untouched
        self.assertEqual(self.family.head_full_name, "سمير يوسف علي")
        self.assertEqual(self.family.housing_status, self.housing_tent)
        self.assertIsNone(self.family.last_updated_by)

    def test_tc_s25_manual_family_update_records_last_updated_by(self):
        self.client.force_login(self.staff_user)
        update_url = reverse(
            "dashboard_family_update", kwargs={"family_id": self.family.id}
        )
        res = self.client.post(
            update_url,
            {
                "head_national_id": self.family.head_national_id,
                "head_full_name": "سمير يوسف علي (تصحيح إداري)",
                "head_gender": str(self.gender_male.id),
                "marital_status": str(self.marital_married.id),
                "mobile_1": "0594000001",
                "mobile_2": "",
                "family_size": "4",
                "housing_status": str(self.housing_tent.id),
                "spouse_national_id": "964000001",
                "spouse_full_name": "هالة محمد",
            },
        )
        self.assertEqual(res.status_code, 200)
        self.family.refresh_from_db()
        self.assertEqual(self.family.last_updated_by, self.staff_user)

    def test_axis1_family_detail_includes_update_request_id_for_linking(self):
        self.client.force_login(self.staff_user)
        detail_url = reverse(
            "dashboard_family_detail", kwargs={"family_id": self.family.id}
        )
        res = self.client.get(detail_url)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(
            res.json()["family"]["update_request_id"], self.update_request.id
        )


class DashboardSettingsLookupsTests(TestCase):
    """Tests for settings page shell and dynamic lookup CRUD/toggle (TASK-15)."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_single = MaritalStatus.objects.get(code="single")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.special_elderly = SpecialCaseType.objects.get(code="elderly")
        self.injury_burns = InjuryType.objects.get(code="burns")

        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username="reviewer_settings",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.primary_admin = User.objects.create_user(
            username="env_primary_admin",
            password="StrongPassword123!",
            is_staff=True,
            is_superuser=True,
        )
        self.regular_user = User.objects.create_user(
            username="non_staff_user",
            password="StrongPassword123!",
            is_staff=False,
        )

        self.family = Family.objects.create(
            head_national_id="991100001",
            head_full_name="راشد محمود سالم",
            head_gender=self.gender_male,
            marital_status=self.marital_single,
            mobile_1="0599110001",
            family_size=1,
            housing_status=self.housing_tent,
            head_is_special_case=True,
            head_special_case_type=self.special_elderly,
        )

    # --- Failure cases ---

    def test_tc_f34_settings_requires_staff(self):
        settings_url = reverse("dashboard_settings")
        create_url = reverse("dashboard_lookup_create", kwargs={"lookup_key": "housing_status"})

        # Unauthenticated redirects to dashboard login
        res = self.client.get(settings_url)
        self.assertRedirects(
            res,
            f"{reverse('dashboard_login')}?next={settings_url}",
            fetch_redirect_response=False,
        )
        res_post = self.client.post(create_url, {"name_ar": "مركز إيواء"})
        self.assertRedirects(
            res_post,
            f"{reverse('dashboard_login')}?next={create_url}",
            fetch_redirect_response=False,
        )

        # Beneficiary session alone is redirected
        anon_client = Client()
        session = anon_client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()
        res_benef = anon_client.get(settings_url)
        self.assertRedirects(
            res_benef,
            f"{reverse('dashboard_login')}?next={settings_url}",
            fetch_redirect_response=False,
        )

        # Non-staff authenticated user gets 403
        self.client.force_login(self.regular_user)
        self.assertEqual(self.client.get(settings_url).status_code, 403)
        self.assertEqual(self.client.post(create_url, {"name_ar": "مركز إيواء"}).status_code, 403)

    def test_tc_f36_reject_empty_duplicate_and_disallowed_lookups(self):
        self.client.force_login(self.staff_user)

        # Empty name rejected
        res_empty = self.client.post(
            reverse("dashboard_lookup_create", kwargs={"lookup_key": "housing_status"}),
            {"name_ar": "   "},
        )
        self.assertEqual(res_empty.status_code, 400)
        self.assertFalse(res_empty.json()["ok"])

        # Duplicate name rejected
        res_dup = self.client.post(
            reverse("dashboard_lookup_create", kwargs={"lookup_key": "housing_status"}),
            {"name_ar": self.housing_tent.name_ar},
        )
        self.assertEqual(res_dup.status_code, 400)
        self.assertFalse(res_dup.json()["ok"])

        # Disallowed lookups (gender / marital_status) rejected
        for forbidden_key in ("gender", "marital_status", "unknown_table"):
            res_bad = self.client.post(
                reverse("dashboard_lookup_create", kwargs={"lookup_key": forbidden_key}),
                {"name_ar": "قيمة اختبارية"},
            )
            self.assertEqual(res_bad.status_code, 400)
            self.assertFalse(res_bad.json()["ok"])

        # Duplicate name on update rejected
        other = HousingStatus.objects.get(code="rented")
        res_upd_dup = self.client.post(
            reverse(
                "dashboard_lookup_update",
                kwargs={"lookup_key": "housing_status", "item_id": other.id},
            ),
            {"name_ar": self.housing_tent.name_ar},
        )
        self.assertEqual(res_upd_dup.status_code, 400)

    def test_tc_f37_cannot_delete_used_lookup_item(self):
        self.client.force_login(self.staff_user)

        # HousingStatus used by self.family
        res_del_housing = self.client.post(
            reverse(
                "dashboard_lookup_delete",
                kwargs={"lookup_key": "housing_status", "item_id": self.housing_tent.id},
            )
        )
        self.assertEqual(res_del_housing.status_code, 400)
        self.assertTrue(HousingStatus.objects.filter(id=self.housing_tent.id).exists())

        # SpecialCaseType used by self.family head
        res_del_sc = self.client.post(
            reverse(
                "dashboard_lookup_delete",
                kwargs={"lookup_key": "special_case_type", "item_id": self.special_elderly.id},
            )
        )
        self.assertEqual(res_del_sc.status_code, 400)
        self.assertTrue(SpecialCaseType.objects.filter(id=self.special_elderly.id).exists())

        # InjuryType used only by FamilyMember
        FamilyMember.objects.create(
            family=self.family,
            national_id="991100099",
            full_name="فرد مصاب",
            is_injured=True,
            injury_date=date(2024, 1, 10),
            injury_type=self.injury_burns,
        )
        res_del_inj = self.client.post(
            reverse(
                "dashboard_lookup_delete",
                kwargs={"lookup_key": "injury_type", "item_id": self.injury_burns.id},
            )
        )
        self.assertEqual(res_del_inj.status_code, 400)
        self.assertTrue(InjuryType.objects.filter(id=self.injury_burns.id).exists())

    # --- Success cases ---

    def test_tc_s26_create_update_delete_unused_lookups_and_nav_links(self):
        self.client.force_login(self.staff_user)

        # Navigation link appears on dashboard home, requests, and settings
        for url_name in ("dashboard_home", "dashboard_requests", "dashboard_settings"):
            page = self.client.get(reverse(url_name))
            self.assertEqual(page.status_code, 200)
            self.assertContains(page, reverse("dashboard_settings"))
            self.assertContains(page, "الإعدادات")

        # Create, update, and delete across all three editable lookups
        for lookup_key, model_cls, initial_name, updated_name in [
            ("housing_status", HousingStatus, "مدرسة إيواء", "مركز إيواء مؤقت"),
            ("special_case_type", SpecialCaseType, "مريض كلى", "مرضى الكلى"),
            ("injury_type", InjuryType, "إصابة سمعية", "فقدان سمع جزئي"),
        ]:
            prev_max = model_cls.objects.order_by("-sort_order").first().sort_order
            res_create = self.client.post(
                reverse("dashboard_lookup_create", kwargs={"lookup_key": lookup_key}),
                {"name_ar": initial_name},
            )
            self.assertEqual(res_create.status_code, 201)
            item_data = res_create.json()["item"]
            self.assertEqual(item_data["name_ar"], initial_name)
            self.assertTrue(item_data["code"].startswith(f"{lookup_key}_"))
            self.assertEqual(item_data["sort_order"], prev_max + 1)
            self.assertTrue(item_data["can_delete"])

            item_id = item_data["id"]
            res_update = self.client.post(
                reverse(
                    "dashboard_lookup_update",
                    kwargs={"lookup_key": lookup_key, "item_id": item_id},
                ),
                {"name_ar": updated_name},
            )
            self.assertEqual(res_update.status_code, 200)
            self.assertEqual(model_cls.objects.get(pk=item_id).name_ar, updated_name)

            res_delete = self.client.post(
                reverse(
                    "dashboard_lookup_delete",
                    kwargs={"lookup_key": lookup_key, "item_id": item_id},
                )
            )
            self.assertEqual(res_delete.status_code, 200)
            self.assertFalse(model_cls.objects.filter(pk=item_id).exists())

    def test_tc_s27_toggle_used_lookup_active_preserves_existing_records(self):
        self.client.force_login(self.staff_user)

        toggle_url = reverse(
            "dashboard_lookup_toggle",
            kwargs={"lookup_key": "housing_status", "item_id": self.housing_tent.id},
        )
        res_off = self.client.post(toggle_url)
        self.assertEqual(res_off.status_code, 200)
        self.assertFalse(res_off.json()["item"]["is_active"])
        self.housing_tent.refresh_from_db()
        self.assertFalse(self.housing_tent.is_active)

        # Existing record remains intact
        self.family.refresh_from_db()
        self.assertEqual(self.family.housing_status_id, self.housing_tent.id)

        # Hidden from active options on dashboard filter
        dash_res = self.client.get(reverse("dashboard_home"))
        self.assertNotIn(self.housing_tent, list(dash_res.context["housing_statuses"]))

        # Re-enable
        res_on = self.client.post(toggle_url)
        self.assertEqual(res_on.status_code, 200)
        self.assertTrue(res_on.json()["item"]["is_active"])
        self.housing_tent.refresh_from_db()
        self.assertTrue(self.housing_tent.is_active)

    def test_accounts_tab_visible_only_to_primary_admin(self):
        with patch.dict(os.environ, {"ADMIN_USERNAME": "env_primary_admin"}):
            # Regular staff does NOT see accounts tab
            self.client.force_login(self.staff_user)
            res_staff = self.client.get(reverse("dashboard_settings"))
            self.assertEqual(res_staff.status_code, 200)
            self.assertNotContains(res_staff, "إدارة الحسابات")

            # Primary admin sees accounts tab
            self.client.force_login(self.primary_admin)
            res_primary = self.client.get(reverse("dashboard_settings"))
            self.assertEqual(res_primary.status_code, 200)
            self.assertContains(res_primary, "إدارة الحسابات")


class DashboardSettingsPasswordChangeTests(TestCase):
    """Tests for personal password change tab in settings (TASK-16)."""

    def setUp(self):
        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username="reviewer_pw",
            password="OldPassword123!",
            is_staff=True,
        )
        self.primary_admin = User.objects.create_user(
            username="env_admin_pw",
            password="AdminOldPassword123!",
            is_staff=True,
            is_superuser=True,
        )
        self.regular_user = User.objects.create_user(
            username="non_staff_pw",
            password="UserPassword123!",
            is_staff=False,
        )
        self.url = reverse("dashboard_password_change")

    # --- Failure cases ---

    def test_tc_f38_unauthenticated_and_non_staff_blocked(self):
        res = self.client.post(
            self.url,
            {
                "current_password": "OldPassword123!",
                "new_password": "NewPassword123!",
                "confirm_password": "NewPassword123!",
            },
        )
        self.assertRedirects(
            res,
            f"{reverse('dashboard_login')}?next={self.url}",
            fetch_redirect_response=False,
        )

        self.client.force_login(self.regular_user)
        res_forbidden = self.client.post(
            self.url,
            {
                "current_password": "UserPassword123!",
                "new_password": "NewPassword123!",
                "confirm_password": "NewPassword123!",
            },
        )
        self.assertEqual(res_forbidden.status_code, 403)

    def test_tc_f38_reject_wrong_current_short_or_mismatched_password(self):
        self.client.force_login(self.staff_user)

        # Wrong current password
        res_wrong = self.client.post(
            self.url,
            {
                "current_password": "WrongPassword",
                "new_password": "NewPassword123!",
                "confirm_password": "NewPassword123!",
            },
        )
        self.assertEqual(res_wrong.status_code, 400)
        self.assertFalse(res_wrong.json()["ok"])

        # Shorter than 8 characters
        res_short = self.client.post(
            self.url,
            {
                "current_password": "OldPassword123!",
                "new_password": "1234567",
                "confirm_password": "1234567",
            },
        )
        self.assertEqual(res_short.status_code, 400)
        self.assertFalse(res_short.json()["ok"])

        # Mismatched confirmation
        res_mismatch = self.client.post(
            self.url,
            {
                "current_password": "OldPassword123!",
                "new_password": "NewPassword123!",
                "confirm_password": "DifferentPassword123!",
            },
        )
        self.assertEqual(res_mismatch.status_code, 400)
        self.assertFalse(res_mismatch.json()["ok"])

        # Password unchanged
        self.staff_user.refresh_from_db()
        self.assertTrue(self.staff_user.check_password("OldPassword123!"))

    # --- Success cases ---

    def test_tc_s28_change_password_digits_only_keeps_session_and_allows_login(self):
        # Staff user changes to 8-digit password
        self.client.force_login(self.staff_user)
        tab_res = self.client.get(reverse("dashboard_settings") + "?tab=password")
        self.assertEqual(tab_res.status_code, 200)
        self.assertContains(tab_res, self.staff_user.username)
        self.assertContains(tab_res, "readonly")

        res_change = self.client.post(
            self.url,
            {
                "current_password": "OldPassword123!",
                "new_password": "12345678",
                "confirm_password": "12345678",
            },
        )
        self.assertEqual(res_change.status_code, 200)
        self.assertTrue(res_change.json()["ok"])

        # Session stays active after password change (update_session_auth_hash)
        still_logged_in = self.client.get(reverse("dashboard_settings") + "?tab=password")
        self.assertEqual(still_logged_in.status_code, 200)

        # Can log in with the new password
        self.client.logout()
        login_res = self.client.post(
            reverse("dashboard_login"),
            {"username": "reviewer_pw", "password": "12345678"},
        )
        self.assertRedirects(login_res, reverse("dashboard_home"), fetch_redirect_response=False)

    def test_tc_s28_primary_admin_can_change_own_password_and_stay_logged_in(self):
        with patch.dict(os.environ, {"ADMIN_USERNAME": "env_admin_pw"}):
            self.client.force_login(self.primary_admin)
            res_change = self.client.post(
                self.url,
                {
                    "current_password": "AdminOldPassword123!",
                    "new_password": "87654321",
                    "confirm_password": "87654321",
                },
            )
            self.assertEqual(res_change.status_code, 200)
            self.assertTrue(res_change.json()["ok"])

            # Still logged in
            check_res = self.client.get(reverse("dashboard_settings") + "?tab=password")
            self.assertEqual(check_res.status_code, 200)
            self.primary_admin.refresh_from_db()
            self.assertTrue(self.primary_admin.check_password("87654321"))


class DashboardSettingsAccountsTests(TestCase):
    """Tests for reviewer account management restricted to ADMIN_USERNAME (TASK-17)."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_single = MaritalStatus.objects.get(code="single")
        self.housing_tent = HousingStatus.objects.get(code="tent")

        User = get_user_model()
        self.primary_admin = User.objects.create_user(
            username="root_env_admin",
            password="RootPassword123!",
            is_staff=True,
            is_superuser=True,
        )
        self.staff_reviewer = User.objects.create_user(
            username="existing_reviewer",
            password="ReviewerPassword123!",
            is_staff=True,
            is_superuser=False,
        )
        self.create_url = reverse("dashboard_account_create")

    # --- Failure cases ---

    def test_tc_f35_non_primary_staff_gets_403_on_account_endpoints(self):
        delete_url = reverse(
            "dashboard_account_delete", kwargs={"user_id": self.staff_reviewer.id}
        )
        with patch.dict(os.environ, {"ADMIN_USERNAME": "root_env_admin"}):
            # Unauthenticated redirects
            res_anon = self.client.post(
                self.create_url, {"username": "newrev", "password": "Password123"}
            )
            self.assertRedirects(
                res_anon,
                f"{reverse('dashboard_login')}?next={self.create_url}",
                fetch_redirect_response=False,
            )

            # Regular staff gets 403 on create and delete
            self.client.force_login(self.staff_reviewer)
            res_create = self.client.post(
                self.create_url, {"username": "newrev", "password": "Password123"}
            )
            self.assertEqual(res_create.status_code, 403)
            res_delete = self.client.post(delete_url)
            self.assertEqual(res_delete.status_code, 403)

    def test_tc_f39_reject_invalid_new_account_and_primary_admin_deletion(self):
        with patch.dict(os.environ, {"ADMIN_USERNAME": "root_env_admin"}):
            self.client.force_login(self.primary_admin)

            # Username shorter than 2 characters
            res_short_user = self.client.post(
                self.create_url, {"username": "a", "password": "Password123"}
            )
            self.assertEqual(res_short_user.status_code, 400)

            # Duplicate username
            res_dup = self.client.post(
                self.create_url,
                {"username": "existing_reviewer", "password": "Password123"},
            )
            self.assertEqual(res_dup.status_code, 400)

            # Password shorter than 8 characters
            res_short_pw = self.client.post(
                self.create_url, {"username": "valid_user", "password": "1234567"}
            )
            self.assertEqual(res_short_pw.status_code, 400)

            # Attempting to delete primary admin account is blocked
            res_del_primary = self.client.post(
                reverse(
                    "dashboard_account_delete",
                    kwargs={"user_id": self.primary_admin.id},
                )
            )
            self.assertEqual(res_del_primary.status_code, 400)
            self.assertTrue(
                get_user_model().objects.filter(pk=self.primary_admin.id).exists()
            )

    # --- Success cases ---

    def test_tc_s29_primary_admin_creates_reviewer_who_can_login_without_accounts_tab(self):
        with patch.dict(os.environ, {"ADMIN_USERNAME": "root_env_admin"}):
            self.client.force_login(self.primary_admin)

            # Accounts tab lists other staff but excludes primary admin
            tab_res = self.client.get(reverse("dashboard_settings") + "?tab=accounts")
            self.assertEqual(tab_res.status_code, 200)
            self.assertContains(tab_res, "existing_reviewer")
            listed_usernames = [u.username for u in tab_res.context["reviewer_accounts"]]
            self.assertNotIn("root_env_admin", listed_usernames)

            # Create reviewer
            res_create = self.client.post(
                self.create_url,
                {"username": "new_reviewer_1", "password": "12345678"},
            )
            self.assertEqual(res_create.status_code, 201)
            created = get_user_model().objects.get(username="new_reviewer_1")
            self.assertTrue(created.is_staff)
            self.assertFalse(created.is_superuser)

            # New reviewer can log in to dashboard and does NOT see accounts tab
            self.client.logout()
            login_res = self.client.post(
                reverse("dashboard_login"),
                {"username": "new_reviewer_1", "password": "12345678"},
            )
            self.assertRedirects(
                login_res, reverse("dashboard_home"), fetch_redirect_response=False
            )
            settings_res = self.client.get(reverse("dashboard_settings"))
            self.assertEqual(settings_res.status_code, 200)
            self.assertNotContains(settings_res, "إدارة الحسابات")

    def test_tc_s30_delete_reviewer_preserves_reviewed_requests_and_family_history(self):
        family = Family.objects.create(
            head_national_id="993300001",
            head_full_name="محمود إبراهيم خالد",
            head_gender=self.gender_male,
            marital_status=self.marital_single,
            mobile_1="0599330001",
            family_size=1,
            housing_status=self.housing_tent,
            last_updated_by=self.staff_reviewer,
        )
        req = UpdateRequest.objects.create(
            family=family,
            head_full_name="محمود إبراهيم خالد",
            head_gender=self.gender_male,
            marital_status=self.marital_single,
            mobile_1="0599330001",
            family_size=1,
            housing_status=self.housing_tent,
            status=UpdateRequest.Status.APPROVED,
            reviewed_by=self.staff_reviewer,
            reviewed_at=timezone.now(),
        )

        with patch.dict(os.environ, {"ADMIN_USERNAME": "root_env_admin"}):
            self.client.force_login(self.primary_admin)
            res_del = self.client.post(
                reverse(
                    "dashboard_account_delete",
                    kwargs={"user_id": self.staff_reviewer.id},
                )
            )
            self.assertEqual(res_del.status_code, 200)
            self.assertFalse(
                get_user_model().objects.filter(pk=self.staff_reviewer.id).exists()
            )

        # Related records stay intact with NULL reviewer/updater
        family.refresh_from_db()
        req.refresh_from_db()
        self.assertIsNone(family.last_updated_by)
        self.assertIsNone(req.reviewed_by)
        self.assertEqual(req.status, UpdateRequest.Status.APPROVED)


class SchemaAmendmentModelTests(TestCase):
    """Tests for TASK-18 model amendments and updated seed_demo_data."""

    def test_minimal_family_creation_allows_null_optional_fields(self):
        family = Family.objects.create(
            head_national_id="880000001",
            mobile_1="0598000001",
        )
        self.assertIsNone(family.head_full_name)
        self.assertIsNone(family.head_gender)
        self.assertIsNone(family.marital_status)
        self.assertIsNone(family.family_size)
        self.assertIsNone(family.male_children_count)
        self.assertIsNone(family.female_children_count)
        self.assertIsNone(family.housing_status)
        self.assertEqual(str(family), "- (880000001)")

    def test_children_counts_and_member_gender_saved_and_protected(self):
        male = Gender.objects.get(code="male")
        female = Gender.objects.get(code="female")
        family = Family.objects.create(
            head_national_id="880000002",
            mobile_1="0598000002",
            family_size=4,
            male_children_count=1,
            female_children_count=1,
        )
        member = FamilyMember.objects.create(
            family=family,
            national_id="880000003",
            full_name="طفل تجريبي",
            gender=female,
            is_child=True,
        )
        req = UpdateRequest.objects.create(
            family=family,
            mobile_1="0598000002",
            family_size=4,
            male_children_count=1,
            female_children_count=1,
        )
        req_member = UpdateRequestMember.objects.create(
            update_request=req,
            national_id="880000004",
            full_name="طفل آخر",
            gender=male,
            is_child=True,
        )
        self.assertEqual(family.male_children_count, 1)
        self.assertEqual(family.female_children_count, 1)
        self.assertEqual(member.gender, female)
        self.assertEqual(req_member.gender, male)
        with self.assertRaises(ProtectedError):
            female.delete()

    @override_settings(DEBUG=True)
    def test_seed_demo_data_populates_new_fields_idempotently(self):
        out = StringIO()
        call_command("seed_demo_data", stdout=out)
        call_command("seed_demo_data", stdout=out)
        self.assertEqual(Family.objects.count(), 5)
        f1 = Family.objects.get(head_national_id="100000001")
        self.assertEqual(f1.male_children_count, 2)
        self.assertEqual(f1.female_children_count, 1)
        m1 = f1.members.get(national_id="300000001")
        self.assertEqual(m1.gender.code, "male")
        m2 = f1.members.get(national_id="300000002")
        self.assertEqual(m2.gender.code, "female")



class ReviewAmendmentsTests(TestCase):
    """TASK-19: children counts and member gender on /review/ (failure cases first)."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.gender_female = Gender.objects.get(code="female")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="190000001",
            head_full_name="سامي خالد يوسف نصر",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591900001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="290000001",
            spouse_full_name="رنا سامي",
        )
        self.review_url = reverse("review")
        self._login(self.family)

    def _login(self, family):
        session = self.client.session
        session[SESSION_FAMILY_KEY] = family.id
        session.save()

    def _payload(self, **overrides):
        data = {
            "head_full_name": "سامي خالد يوسف نصر",
            "head_gender": str(self.gender_male.id),
            "head_birth_date": "1980-01-01",
            "marital_status": str(self.marital_married.id),
            "mobile_1": "0591900001",
            "mobile_2": "",
            "family_size": "4",
            "male_children_count": "1",
            "female_children_count": "1",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "290000001",
            "spouse_full_name": "رنا سامي",
            "member_count": "0",
        }
        data.update(overrides)
        return data

    def _member(self, **overrides):
        data = {
            "member_count": "1",
            "member_0_full_name": "ليان سامي خالد",
            "member_0_national_id": "390000001",
            "member_0_gender": str(self.gender_female.id),
            "member_0_is_child": "on",
            "member_0_birth_date": "2017-04-12",
        }
        data.update(overrides)
        return data

    # ---------- Failure cases ----------

    def test_tc_f40_children_counts_missing_negative_or_exceeding_family_size(self):
        cases = [
            ({"male_children_count": ""}, "اكتب عدد الأبناء الذكور، واكتب 0 إذا لم يوجد."),
            ({"female_children_count": ""}, "اكتب عدد الأبناء الإناث، واكتب 0 إذا لم يوجد."),
            ({"male_children_count": "-1"}, "عدد الأبناء الذكور لا يكون سالباً. اكتب 0 أو أكثر."),
            (
                {"female_children_count": "abc"},
                "اكتب عدد الأبناء الإناث رقماً صحيحاً بالأرقام الإنجليزية، مثل 0 أو 3.",
            ),
            (
                {"male_children_count": "3", "female_children_count": "2"},
                "عدد الأبناء لا يشمل الأب والأم. "
                "إذا كان عدد الأفراد 4 والحالة الاجتماعية متزوج/ة، فأكبر عدد للأبناء 2.",
            ),
        ]
        for overrides, message in cases:
            with self.subTest(overrides=overrides):
                response = self.client.post(self.review_url, self._payload(**overrides))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, message)
                self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    def test_tc_f41_member_gender_missing_or_inactive(self):
        inactive_gender = Gender.objects.create(
            code="inactive_g", name_ar="جنس معطل", is_active=False
        )
        cases = [
            ("", "اختر جنس الفرد من القائمة."),
            ("abc", "اختر جنس الفرد من القائمة مرة أخرى."),
            (
                str(inactive_gender.id),
                "الخيار المختار في جنس الفرد لم يعد متاحاً. اختر جنس الفرد من القائمة مرة أخرى.",
            ),
        ]
        for gender_value, message in cases:
            with self.subTest(gender=gender_value):
                payload = self._payload(**self._member(member_0_gender=gender_value))
                response = self.client.post(self.review_url, payload)
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, message)
                self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    def test_tc_f43_incomplete_admin_family_must_complete_required_fields(self):
        sparse_family = Family.objects.create(
            head_national_id="190000002", mobile_1="0591900002"
        )
        self.client.logout()
        login_res = self.client.post(
            reverse("login"),
            {"national_id": "190000002", "mobile_last4": "0002"},
        )
        self.assertRedirects(login_res, self.review_url)

        get_res = self.client.get(self.review_url)
        self.assertEqual(get_res.status_code, 200)
        self.assertNotContains(get_res, 'value="None"')
        self.assertContains(get_res, "-- اختر الجنس --")
        self.assertContains(get_res, "-- اختر الحالة الاجتماعية --")
        self.assertContains(get_res, "-- اختر وضع السكن --")

        post_res = self.client.post(
            self.review_url, {"mobile_1": "0591900002", "member_count": "0"}
        )
        self.assertEqual(post_res.status_code, 200)
        for message in [
            "اكتب اسم رب الأسرة رباعياً (الاسم واسم الأب والجد والعائلة).",
            "اختر الجنس من القائمة.",
            "اختر الحالة الاجتماعية من القائمة.",
            "اختر وضع السكن من القائمة.",
            "اكتب عدد أفراد الأسرة كلهم، ومعهم رب الأسرة والزوج/ة.",
            "اكتب عدد الأبناء الذكور، واكتب 0 إذا لم يوجد.",
            "اكتب عدد الأبناء الإناث، واكتب 0 إذا لم يوجد.",
        ]:
            self.assertContains(post_res, message)
        self.assertFalse(UpdateRequest.objects.filter(family=sparse_family).exists())

    # ---------- Success cases ----------

    def test_tc_s31_zero_children_counts_save_successfully(self):
        for male, female in [("0", "0"), ("0", "3"), ("4", "0")]:
            with self.subTest(male=male, female=female):
                response = self.client.post(
                    self.review_url,
                    # Married: the limit is family_size - 2 = 4 (amendment 9.2).
                    self._payload(
                        family_size="6", male_children_count=male, female_children_count=female
                    ),
                )
                self.assertRedirects(response, self.review_url)
                req = UpdateRequest.objects.get(family=self.family)
                self.assertEqual(req.male_children_count, int(male))
                self.assertEqual(req.female_children_count, int(female))
                self.assertEqual(req.status, UpdateRequest.Status.PENDING)
        self.family.refresh_from_db()
        self.assertIsNone(self.family.male_children_count)
        self.assertIsNone(self.family.female_children_count)

    def test_tc_s32_member_gender_saved_and_prefilled_on_review(self):
        payload = self._payload(
            **self._member(
                member_count="2",
                member_1_full_name="عمر سامي خالد",
                member_1_national_id="390000002",
                member_1_gender=str(self.gender_male.id),
                member_1_is_injured="on",
                member_1_is_special_case="on",
                member_1_injury_date="2024-02-01",
                member_1_injury_type=str(InjuryType.objects.get(code="burns").id),
                member_1_special_case_type=str(
                    SpecialCaseType.objects.get(code="disability").id
                ),
            )
        )
        response = self.client.post(self.review_url, payload)
        self.assertRedirects(response, self.review_url)

        req = UpdateRequest.objects.get(family=self.family)
        self.assertEqual(req.members.get(national_id="390000001").gender, self.gender_female)
        self.assertEqual(req.members.get(national_id="390000002").gender, self.gender_male)
        self.assertEqual(self.family.members.count(), 0)

        get_res = self.client.get(self.review_url)
        self.assertContains(get_res, 'name="member_0_gender"')
        self.assertContains(get_res, f'value="{self.gender_female.id}" selected')
        self.assertContains(get_res, 'name="male_children_count" value="1"')
        self.assertContains(get_res, 'name="female_children_count" value="1"')


class AdminAmendmentsTests(TestCase):
    """TASK-20: relaxed admin create/edit, null-safe display, and new fields in modals/approval."""

    def setUp(self):
        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username="amend_admin", password="StrongAdminPassword123!", is_staff=True
        )
        self.client.force_login(self.staff_user)
        self.gender_male = Gender.objects.get(code="male")
        self.gender_female = Gender.objects.get(code="female")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.create_url = reverse("dashboard_family_create")
        self.dashboard_url = reverse("dashboard_home")
        self.existing = Family.objects.create(
            head_national_id="200000901",
            head_full_name="أسرة قائمة للاختبار",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0592000901",
            family_size=4,
            male_children_count=1,
            female_children_count=1,
            housing_status=self.housing_tent,
            spouse_national_id="200000902",
            spouse_full_name="زوجة الاختبار",
        )

    # ---------- Failure cases ----------

    def test_tc_f42_admin_create_and_update_reject_missing_or_invalid_id_and_mobile(self):
        update_url = reverse("dashboard_family_update", args=[self.existing.id])
        cases = [
            ({"head_national_id": "", "mobile_1": "0592000999"}, "حقل رقم هوية رب الأسرة إجباري."),
            ({"head_national_id": "12345", "mobile_1": "0592000999"}, "رقم هوية رب الأسرة"),
            ({"head_national_id": "200000999", "mobile_1": ""}, "حقل رقم الجوال 1 إجباري."),
            ({"head_national_id": "200000999", "mobile_1": "0792000999"}, "رقم الجوال 1"),
        ]
        for payload, message in cases:
            for url in (self.create_url, update_url):
                with self.subTest(url=url, payload=payload):
                    res = self.client.post(url, payload)
                    self.assertEqual(res.status_code, 400)
                    self.assertIn(message, " ".join(res.json()["errors"]))

        other = Family.objects.create(head_national_id="200000903", mobile_1="0592000903")
        dup_payload = {"head_national_id": "200000901", "mobile_1": "0592000999"}
        res_dup_create = self.client.post(self.create_url, dup_payload)
        res_dup_update = self.client.post(
            reverse("dashboard_family_update", args=[other.id]), dup_payload
        )
        for res in (res_dup_create, res_dup_update):
            self.assertEqual(res.status_code, 400)
            self.assertIn("مسجل بالفعل", " ".join(res.json()["errors"]))
        self.assertFalse(Family.objects.filter(head_national_id="200000999").exists())
        other.refresh_from_db()
        self.assertEqual(other.head_national_id, "200000903")

    # ---------- Success cases ----------

    def test_tc_s33_admin_create_and_update_with_id_and_mobile_only(self):
        res = self.client.post(
            self.create_url, {"head_national_id": "200000904", "mobile_1": "0592000904"}
        )
        self.assertEqual(res.status_code, 201)
        created = Family.objects.get(head_national_id="200000904")
        self.assertIsNone(created.head_full_name)
        self.assertIsNone(created.head_gender)
        self.assertIsNone(created.marital_status)
        self.assertIsNone(created.family_size)
        self.assertIsNone(created.housing_status)
        self.assertEqual(created.last_updated_by, self.staff_user)
        self.assertEqual(res.json()["family"]["head_gender_name"], "")

        update_res = self.client.post(
            reverse("dashboard_family_update", args=[created.id]),
            {"head_national_id": "200000905", "mobile_1": "0592000905"},
        )
        self.assertEqual(update_res.status_code, 200)
        created.refresh_from_db()
        self.assertEqual(created.head_national_id, "200000905")
        self.assertEqual(created.mobile_1, "0592000905")

        # Table and preview render the incomplete family with "-" placeholders
        table_res = self.client.get(self.dashboard_url, {"q": "200000905"})
        self.assertEqual(table_res.status_code, 200)
        self.assertContains(table_res, "200000905")
        self.assertNotContains(table_res, ">None<")
        detail_res = self.client.get(reverse("dashboard_family_detail", args=[created.id]))
        self.assertEqual(detail_res.status_code, 200)
        self.assertEqual(detail_res.json()["family"]["marital_status_code"], "")

        # The head of household can log in and open /review/
        self.client.logout()
        login_res = self.client.post(
            reverse("login"), {"national_id": "200000905", "mobile_last4": "0905"}
        )
        self.assertRedirects(login_res, reverse("review"))
        self.assertEqual(self.client.get(reverse("review")).status_code, 200)

    def test_tc_s34_preview_diff_and_approve_carry_children_counts_and_member_gender(self):
        FamilyMember.objects.create(
            family=self.existing,
            national_id="300000901",
            full_name="ابن الاختبار",
            gender=self.gender_male,
            is_child=True,
            birth_date=date(2016, 1, 1),
        )
        detail = self.client.get(
            reverse("dashboard_family_detail", args=[self.existing.id])
        ).json()["family"]
        self.assertEqual(detail["male_children_count"], 1)
        self.assertEqual(detail["female_children_count"], 1)
        self.assertEqual(detail["members"][0]["gender_name"], "ذكر")

        req = UpdateRequest.objects.create(
            family=self.existing,
            head_full_name=self.existing.head_full_name,
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1=self.existing.mobile_1,
            family_size=4,
            male_children_count=2,
            female_children_count=0,
            housing_status=self.housing_tent,
            spouse_national_id="200000902",
            spouse_full_name="زوجة الاختبار",
        )
        UpdateRequestMember.objects.create(
            update_request=req,
            national_id="300000901",
            full_name="ابن الاختبار",
            gender=self.gender_female,
            is_child=True,
            birth_date=date(2016, 1, 1),
        )

        req_detail = self.client.get(
            reverse("dashboard_request_detail", args=[req.id])
        ).json()["request"]
        self.assertEqual(req_detail["male_children_count"], 2)
        self.assertEqual(req_detail["female_children_count"], 0)
        family_changes = req_detail["diff"]["family_changes"]
        self.assertEqual(family_changes["male_children_count"]["old_display"], "1")
        self.assertEqual(family_changes["female_children_count"]["new_display"], "0")
        member_diff = req_detail["diff"]["member_diffs"][0]
        self.assertEqual(member_diff["change_type"], "modified")
        self.assertEqual(member_diff["gender_name"], "أنثى")
        self.assertEqual(member_diff["changed_fields"]["gender"]["old_display"], "ذكر")

        approve_res = self.client.post(reverse("dashboard_request_approve", args=[req.id]))
        self.assertEqual(approve_res.status_code, 200)
        self.existing.refresh_from_db()
        self.assertEqual(self.existing.male_children_count, 2)
        self.assertEqual(self.existing.female_children_count, 0)
        self.assertEqual(
            self.existing.members.get(national_id="300000901").gender, self.gender_female
        )


class AmendmentsEndToEndTests(TestCase):
    """TASK-21: full amendments flow from admin quick-add to beneficiary submit to admin approval."""

    def setUp(self):
        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username="e2e_admin", password="StrongAdminPassword123!", is_staff=True
        )
        self.gender_male = Gender.objects.get(code="male")
        self.gender_female = Gender.objects.get(code="female")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")

    def test_admin_quick_add_then_beneficiary_completes_then_admin_approves(self):
        admin_client = Client()
        admin_client.force_login(self.staff_user)
        beneficiary_client = Client()

        # 1) Admin adds a family with national ID and mobile only (TC-S33)
        create_res = admin_client.post(
            reverse("dashboard_family_create"),
            {"head_national_id": "210000001", "mobile_1": "0592100001"},
        )
        self.assertEqual(create_res.status_code, 201)
        family = Family.objects.get(head_national_id="210000001")

        # 2) Beneficiary logs in; submitting without completing data fails (TC-F43)
        login_res = beneficiary_client.post(
            reverse("login"), {"national_id": "210000001", "mobile_last4": "0001"}
        )
        self.assertRedirects(login_res, reverse("review"))
        incomplete_res = beneficiary_client.post(
            reverse("review"), {"mobile_1": "0592100001", "member_count": "0"}
        )
        self.assertEqual(incomplete_res.status_code, 200)
        self.assertContains(incomplete_res, "اكتب عدد الأبناء الذكور، واكتب 0 إذا لم يوجد.")
        self.assertFalse(UpdateRequest.objects.filter(family=family).exists())

        # 3) Beneficiary completes data with zero female children and a gendered member
        #    (TC-S31, TC-S32)
        submit_res = beneficiary_client.post(
            reverse("review"),
            {
                "head_full_name": "مازن فؤاد سليم داود",
                "head_gender": str(self.gender_male.id),
                "head_birth_date": "1980-01-01",
                "marital_status": str(self.marital_married.id),
                "mobile_1": "0592100001",
                "mobile_2": "",
                "family_size": "3",
                "male_children_count": "1",
                "female_children_count": "0",
                "housing_status": str(self.housing_tent.id),
                "spouse_national_id": "210000002",
                "spouse_full_name": "سلوى مازن",
                "member_count": "1",
                "member_0_full_name": "فؤاد مازن فؤاد",
                "member_0_national_id": "310000001",
                "member_0_gender": str(self.gender_male.id),
                "member_0_is_child": "on",
                "member_0_birth_date": "2018-06-15",
            },
        )
        self.assertRedirects(submit_res, reverse("review"))
        update_request = UpdateRequest.objects.get(family=family)
        family.refresh_from_db()
        self.assertIsNone(family.head_full_name)
        self.assertIsNone(family.male_children_count)

        # 4) Admin sees the new fields in the request diff and approves (TC-S34)
        detail = admin_client.get(
            reverse("dashboard_request_detail", args=[update_request.id])
        ).json()["request"]
        self.assertEqual(detail["male_children_count"], 1)
        self.assertEqual(detail["female_children_count"], 0)
        self.assertEqual(detail["diff"]["family_changes"]["male_children_count"]["old_display"], "-")
        self.assertEqual(detail["diff"]["member_diffs"][0]["change_type"], "new")
        self.assertEqual(detail["diff"]["member_diffs"][0]["gender_name"], "ذكر")

        approve_res = admin_client.post(
            reverse("dashboard_request_approve", args=[update_request.id])
        )
        self.assertEqual(approve_res.status_code, 200)

        # 5) Approved values are migrated and shown in the family preview modal
        preview = admin_client.get(
            reverse("dashboard_family_detail", args=[family.id])
        ).json()["family"]
        self.assertEqual(preview["head_full_name"], "مازن فؤاد سليم داود")
        self.assertEqual(preview["male_children_count"], 1)
        self.assertEqual(preview["female_children_count"], 0)
        self.assertEqual(preview["members"][0]["gender_name"], "ذكر")
        self.assertEqual(preview["request_status_code"], UpdateRequest.Status.APPROVED)


class ProductionSettingsTests(TestCase):
    """TASK-22: production settings are read from environment variables (TC-F44, TC-S35)."""

    SETTINGS_PATH = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "settings.py"
    )

    def _load_settings(self, **env):
        import runpy

        with patch.dict(os.environ, env):
            return runpy.run_path(self.SETTINGS_PATH)

    def test_missing_secret_key_in_production_raises(self):
        from django.core.exceptions import ImproperlyConfigured

        with self.assertRaises(ImproperlyConfigured):
            self._load_settings(DJANGO_DEBUG="False", DJANGO_SECRET_KEY="")

    def test_production_settings_enable_secure_options(self):
        loaded = self._load_settings(
            DJANGO_DEBUG="False",
            DJANGO_SECRET_KEY="test-only-" + "x" * 50,
            DJANGO_ALLOWED_HOSTS="example.test, www.example.test",
            DJANGO_CSRF_TRUSTED_ORIGINS="https://example.test",
        )
        self.assertFalse(loaded["DEBUG"])
        self.assertEqual(loaded["ALLOWED_HOSTS"], ["example.test", "www.example.test"])
        self.assertEqual(loaded["CSRF_TRUSTED_ORIGINS"], ["https://example.test"])
        self.assertTrue(loaded["SESSION_COOKIE_SECURE"])
        self.assertTrue(loaded["CSRF_COOKIE_SECURE"])
        self.assertTrue(loaded["SECURE_SSL_REDIRECT"])
        self.assertEqual(loaded["SECURE_PROXY_SSL_HEADER"], ("HTTP_X_FORWARDED_PROTO", "https"))
        self.assertGreater(loaded["SECURE_HSTS_SECONDS"], 0)
        self.assertEqual(loaded["TIME_ZONE"], "Asia/Gaza")
        self.assertEqual(loaded["LANGUAGE_CODE"], "ar")

    def test_debug_uses_development_key_fallback(self):
        loaded = self._load_settings(DJANGO_DEBUG="True", DJANGO_SECRET_KEY="")
        self.assertTrue(loaded["DEBUG"])
        self.assertTrue(loaded["SECRET_KEY"].startswith("django-insecure-"))
        self.assertNotIn("SECURE_SSL_REDIRECT", loaded)

    def test_vercel_system_domains_are_allowed(self):
        loaded = self._load_settings(
            DJANGO_DEBUG="False",
            DJANGO_SECRET_KEY="test-only-" + "x" * 50,
            DJANGO_ALLOWED_HOSTS="",
            DJANGO_CSRF_TRUSTED_ORIGINS="",
            VERCEL_URL="app-abc123.vercel.app",
            VERCEL_BRANCH_URL="app-git-dev.vercel.app",
            VERCEL_PROJECT_PRODUCTION_URL="app.vercel.app",
        )
        self.assertEqual(
            loaded["ALLOWED_HOSTS"],
            ["app-abc123.vercel.app", "app-git-dev.vercel.app", "app.vercel.app"],
        )
        self.assertIn("https://app-abc123.vercel.app", loaded["CSRF_TRUSTED_ORIGINS"])

    def test_tc_s38_uses_sqlite_without_database_url(self):
        loaded = self._load_settings(DJANGO_DEBUG="True", DATABASE_URL="")
        self.assertEqual(loaded["DATABASES"]["default"]["ENGINE"], "django.db.backends.sqlite3")

    def test_tc_s38_uses_postgres_with_database_url(self):
        loaded = self._load_settings(
            DJANGO_DEBUG="True",
            DATABASE_URL="postgres://user:pass@db.example.test:5432/appdb",
        )
        db = loaded["DATABASES"]["default"]
        self.assertEqual(db["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(db["NAME"], "appdb")
        self.assertEqual(db["HOST"], "db.example.test")
        self.assertEqual(db["CONN_MAX_AGE"], 0)
        self.assertEqual(db["OPTIONS"]["sslmode"], "require")

    def test_tc_s38_whitenoise_configured_after_security_middleware(self):
        loaded = self._load_settings(DJANGO_DEBUG="True")
        middleware = loaded["MIDDLEWARE"]
        self.assertEqual(
            middleware.index("whitenoise.middleware.WhiteNoiseMiddleware"),
            middleware.index("django.middleware.security.SecurityMiddleware") + 1,
        )
        self.assertEqual(
            loaded["STORAGES"]["staticfiles"]["BACKEND"],
            "whitenoise.storage.CompressedManifestStaticFilesStorage",
        )
        self.assertTrue(str(loaded["STATIC_ROOT"]).endswith("staticfiles"))


class LoginLockoutTests(TestCase):
    """TASK-23: brute-force lockout by identifier and IP (TC-F45 to TC-F47, TC-S36)."""

    def setUp(self):
        self.login_url = reverse("login")
        self.review_url = reverse("review")
        self.dashboard_login_url = reverse("dashboard_login")
        self.dashboard_url = reverse("dashboard_home")
        self.family = Family.objects.create(
            head_national_id="300000001",
            mobile_1="0590000301",
            spouse_national_id="400000001",
        )
        get_user_model().objects.create_user(
            username="lock_staff", password="LockStaffPass123!", is_staff=True
        )

    def _beneficiary_post(self, national_id, last4, ip="10.0.0.1"):
        return self.client.post(
            self.login_url,
            {"national_id": national_id, "mobile_last4": last4},
            HTTP_X_FORWARDED_FOR=f"{ip}, 172.16.0.1",
        )

    def _locked_message(self):
        from .services import get_login_locked_message

        return get_login_locked_message()

    # --- Failure cases ---

    def test_tc_f45_five_failures_lock_id_even_with_correct_credentials(self):
        for _ in range(5):
            response = self._beneficiary_post("300000001", "9999")
            self.assertContains(response, INVALID_CREDENTIALS_ERROR)

        response = self._beneficiary_post("300000001", "0301")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self._locked_message())
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)

        # Same message for an unknown ID locked the same way: existence is not revealed.
        for _ in range(5):
            self._beneficiary_post("399999999", "9999", ip="10.0.0.2")
        response = self._beneficiary_post("399999999", "9999", ip="10.0.0.2")
        self.assertContains(response, self._locked_message())

    def test_tc_f45_spouse_attempts_count_as_failures(self):
        for _ in range(5):
            response = self._beneficiary_post("400000001", "0301")
            self.assertContains(response, SPOUSE_LOGIN_ERROR)
        response = self._beneficiary_post("400000001", "0301")
        self.assertContains(response, self._locked_message())

    def test_tc_f46_twenty_failures_from_one_ip_lock_that_ip(self):
        for index in range(20):
            self._beneficiary_post(f"5000000{index:02d}", "9999")

        response = self._beneficiary_post("300000001", "0301")
        self.assertContains(response, self._locked_message())
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)

        # Another IP is not affected.
        response = self._beneficiary_post("300000001", "0301", ip="10.0.0.9")
        self.assertRedirects(response, self.review_url)

    def test_tc_f46_ip_window_expires_before_reaching_limit(self):
        from datetime import timedelta as _td

        start = timezone.now()
        with patch("django.utils.timezone.now", return_value=start):
            for index in range(19):
                self._beneficiary_post(f"6000000{index:02d}", "9999")
        with patch("django.utils.timezone.now", return_value=start + _td(minutes=16)):
            self._beneficiary_post("600000099", "9999")
            response = self._beneficiary_post("300000001", "0301")
        self.assertRedirects(response, self.review_url, fetch_redirect_response=False)

    def test_tc_f47_five_failures_lock_dashboard_username(self):
        for _ in range(5):
            response = self.client.post(
                self.dashboard_login_url,
                {"username": "lock_staff", "password": "wrong-password"},
            )
            self.assertContains(response, "اسم المستخدم أو كلمة المرور غير صحيحة")

        response = self.client.post(
            self.dashboard_login_url,
            {"username": "lock_staff", "password": "LockStaffPass123!"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self._locked_message())
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    @override_settings(LOGIN_LOCKOUT_MAX_FAILURES=2, LOGIN_LOCKOUT_MINUTES=5)
    def test_lockout_thresholds_are_configurable(self):
        for _ in range(2):
            self._beneficiary_post("300000001", "9999")
        response = self._beneficiary_post("300000001", "0301")
        self.assertContains(response, self._locked_message())
        self.assertIn("5 دقيقة", self._locked_message())

    # --- TASK-35: daily limit (TC-F68, TC-F69, TC-S52) ---

    def _daily_locked_message(self):
        from .services import get_login_daily_locked_message

        return get_login_daily_locked_message()

    def _dashboard_post(self, password, username="lock_staff"):
        return self.client.post(
            self.dashboard_login_url, {"username": username, "password": password}
        )

    def test_tc_f68_ten_failures_in_a_day_lock_beneficiary_id(self):
        from datetime import timedelta as _td

        start = timezone.now()
        with patch("django.utils.timezone.now", return_value=start):
            for _ in range(5):
                self._beneficiary_post("300000001", "9999")
        # The 15-minute lock has ended; five more failures reach the daily limit.
        later = start + _td(minutes=16)
        with patch("django.utils.timezone.now", return_value=later):
            for _ in range(4):
                response = self._beneficiary_post("300000001", "9999")
                self.assertContains(response, INVALID_CREDENTIALS_ERROR)
            self._beneficiary_post("300000001", "9999")
            response = self._beneficiary_post("300000001", "0301")
        self.assertContains(response, self._daily_locked_message())
        self.assertNotContains(response, self._locked_message())
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)

        # Still locked with correct data after the 15-minute lock, until 24h from the first failure.
        with patch("django.utils.timezone.now", return_value=start + _td(hours=23, minutes=59)):
            response = self._beneficiary_post("300000001", "0301", ip="10.0.0.5")
        self.assertContains(response, self._daily_locked_message())
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)

    def test_tc_f68_daily_message_does_not_reveal_unknown_id(self):
        from datetime import timedelta as _td

        start = timezone.now()
        for offset in (0, 16):
            with patch("django.utils.timezone.now", return_value=start + _td(minutes=offset)):
                for _ in range(5):
                    self._beneficiary_post("399999999", "9999")
        with patch("django.utils.timezone.now", return_value=start + _td(minutes=40)):
            response = self._beneficiary_post("399999999", "9999")
        self.assertContains(response, self._daily_locked_message())

    def test_tc_f69_ten_failures_in_a_day_lock_dashboard_username(self):
        from datetime import timedelta as _td

        start = timezone.now()
        with patch("django.utils.timezone.now", return_value=start):
            for _ in range(5):
                self._dashboard_post("wrong-password")
        with patch("django.utils.timezone.now", return_value=start + _td(minutes=16)):
            for _ in range(5):
                self._dashboard_post("wrong-password")
        with patch("django.utils.timezone.now", return_value=start + _td(hours=12)):
            response = self._dashboard_post("LockStaffPass123!")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self._daily_locked_message())
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    @override_settings(LOGIN_DAILY_MAX_FAILURES=3, LOGIN_DAILY_LOCKOUT_HOURS=2)
    def test_daily_thresholds_are_configurable(self):
        for _ in range(3):
            self._beneficiary_post("300000001", "9999")
        response = self._beneficiary_post("300000001", "0301")
        self.assertContains(response, self._daily_locked_message())
        self.assertIn("2 ساعة", self._daily_locked_message())

    def test_tc_s52_login_allowed_after_daily_window(self):
        from datetime import timedelta as _td

        start = timezone.now()
        for offset in (0, 16):
            with patch("django.utils.timezone.now", return_value=start + _td(minutes=offset)):
                for _ in range(5):
                    self._beneficiary_post("300000001", "9999")
        with patch("django.utils.timezone.now", return_value=start + _td(hours=24, minutes=1)):
            response = self._beneficiary_post("300000001", "0301")
        self.assertRedirects(response, self.review_url, fetch_redirect_response=False)

    def test_tc_s52_failures_spread_over_more_than_a_day_do_not_lock(self):
        from datetime import timedelta as _td

        start = timezone.now()
        with patch("django.utils.timezone.now", return_value=start):
            for _ in range(5):
                self._beneficiary_post("300000001", "9999")
        with patch("django.utils.timezone.now", return_value=start + _td(hours=25)):
            for _ in range(4):
                self._beneficiary_post("300000001", "9999")
            response = self._beneficiary_post("300000001", "0301")
        self.assertRedirects(response, self.review_url, fetch_redirect_response=False)

    def test_tc_s52_successful_login_resets_daily_counter(self):
        from datetime import timedelta as _td

        from .models import LoginAttempt
        from .services import beneficiary_lockout_key, daily_lockout_key, staff_lockout_key

        start = timezone.now()
        with patch("django.utils.timezone.now", return_value=start):
            for _ in range(5):
                self._beneficiary_post("300000001", "9999")
        # After the 15-minute lock: 9 daily failures, then a successful login.
        with patch("django.utils.timezone.now", return_value=start + _td(minutes=16)):
            for _ in range(4):
                self._beneficiary_post("300000001", "9999")
            response = self._beneficiary_post("300000001", "0301")
        self.assertRedirects(response, self.review_url, fetch_redirect_response=False)
        self.assertFalse(
            LoginAttempt.objects.filter(
                key=daily_lockout_key(beneficiary_lockout_key("300000001"))
            ).exists()
        )

        # Without the reset, four more failures would have reached the daily limit.
        self.client.post(reverse("logout"))
        with patch("django.utils.timezone.now", return_value=start + _td(minutes=17)):
            for _ in range(4):
                self._beneficiary_post("300000001", "9999")
            response = self._beneficiary_post("300000001", "0301")
        self.assertRedirects(response, self.review_url, fetch_redirect_response=False)

        # The dashboard login resets the staff daily counter the same way.
        for _ in range(4):
            self._dashboard_post("wrong-password")
        self.assertRedirects(
            self._dashboard_post("LockStaffPass123!"),
            self.dashboard_url,
            fetch_redirect_response=False,
        )
        self.assertFalse(
            LoginAttempt.objects.filter(
                key=daily_lockout_key(staff_lockout_key("lock_staff"))
            ).exists()
        )

    # --- Success cases ---

    def test_tc_s36_login_allowed_after_lock_expires(self):
        from datetime import timedelta as _td

        start = timezone.now()
        with patch("django.utils.timezone.now", return_value=start):
            for _ in range(5):
                self._beneficiary_post("300000001", "9999")
            response = self._beneficiary_post("300000001", "0301")
            self.assertContains(response, self._locked_message())

        with patch("django.utils.timezone.now", return_value=start + _td(minutes=16)):
            response = self._beneficiary_post("300000001", "0301")
        self.assertRedirects(response, self.review_url, fetch_redirect_response=False)

    def test_tc_s36_successful_login_resets_identifier_counter(self):
        from .models import LoginAttempt
        from .services import beneficiary_lockout_key

        for _ in range(4):
            self._beneficiary_post("300000001", "9999")
        response = self._beneficiary_post("300000001", "0301")
        self.assertRedirects(response, self.review_url)
        self.assertFalse(
            LoginAttempt.objects.filter(key=beneficiary_lockout_key("300000001")).exists()
        )

        self.client.post(reverse("logout"))
        for _ in range(4):
            self._beneficiary_post("300000001", "9999")
        response = self._beneficiary_post("300000001", "0301")
        self.assertRedirects(response, self.review_url)

    def test_tc_s36_dashboard_success_resets_counter(self):
        for _ in range(4):
            self.client.post(
                self.dashboard_login_url,
                {"username": "lock_staff", "password": "wrong-password"},
            )
        response = self.client.post(
            self.dashboard_login_url,
            {"username": "lock_staff", "password": "LockStaffPass123!"},
        )
        self.assertRedirects(response, self.dashboard_url, fetch_redirect_response=False)

    def test_client_ip_uses_first_forwarded_value_else_remote_addr(self):
        from django.test import RequestFactory

        from .services import get_client_ip

        factory = RequestFactory()
        request = factory.get("/", HTTP_X_FORWARDED_FOR="203.0.113.5, 10.0.0.1")
        self.assertEqual(get_client_ip(request), "203.0.113.5")
        request = factory.get("/", REMOTE_ADDR="198.51.100.7")
        self.assertEqual(get_client_ip(request), "198.51.100.7")


class ImportExcelCommandTests(TestCase):
    """TASK-27: import_excel command on a generated fake workbook (TC-F49..F53, TC-S39..S42)."""

    MAIN_HEADER = [
        "م", "الهوية", "الاسم", "الجوال", "جوال_2", "الجنس",
        "الحالة_الاجتماعية", "عدد_الافراد", "هوية_الزوج", "اسم_الزوج", "وضع_السكن",
    ]

    def setUp(self):
        import tempfile

        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.log_dir = os.path.join(self.tmp.name, "logs")

    def _main_row(self, head_id, mobile, **extra):
        row = {
            "الهوية": head_id, "الاسم": "رب أسرة وهمي", "الجوال": mobile, "جوال_2": None,
            "الجنس": "ذكر", "الحالة_الاجتماعية": "متزوج/ة", "عدد_الافراد": 4,
            "هوية_الزوج": None, "اسم_الزوج": "", "وضع_السكن": "خيمة",
        }
        row.update(extra)
        return row

    def _workbook(self, main_rows, sheets=None, name="fake.xlsx"):
        import openpyxl

        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "الاساسي"
        ws.append(self.MAIN_HEADER)
        for i, row in enumerate(main_rows, start=1):
            ws.append([i] + [row.get(col) for col in self.MAIN_HEADER[1:]])
        for title, (header, rows) in (sheets or {}).items():
            sub = wb.create_sheet(title)
            sub.append(header)
            for row in rows:
                sub.append(row)
        path = os.path.join(self.tmp.name, name)
        wb.save(path)
        return path

    def _run(self, path, *args):
        out = StringIO()
        call_command("import_excel", path, "--log-dir", self.log_dir, *args, stdout=out)
        logs = sorted(os.listdir(self.log_dir))
        with open(os.path.join(self.log_dir, logs[-1]), encoding="utf-8") as handle:
            return out.getvalue(), handle.read()

    # ---------------------------------------------------------------- failure
    def test_invalid_empty_and_duplicate_head_ids_are_rejected(self):
        path = self._workbook([
            self._main_row(None, "0591111111"),
            self._main_row(12345678, "0591111112"),
            self._main_row(111111111, "0591111113"),
            self._main_row(111111111, "0591111114"),
            self._main_row(222222222, "0591111115"),
        ])
        _, log = self._run(path)
        self.assertEqual(list(Family.objects.values_list("head_national_id", flat=True)), ["222222222"])
        self.assertIn("الشيت: الاساسي | الصف: 2 | رقم هوية رب الأسرة فارغ", log)
        self.assertIn("الصف: 3 | رقم هوية رب الأسرة «12345678» ليس 9 أرقام", log)
        self.assertIn("الصف: 4 | رقم هوية رب الأسرة 111111111 مكرر", log)
        self.assertIn("الصف: 5 | رقم هوية رب الأسرة 111111111 مكرر", log)

    def test_empty_or_invalid_mobile_is_rejected(self):
        path = self._workbook([
            self._main_row(111111111, None),
            self._main_row(222222222, "059111"),
            self._main_row(333333333, "01234567890"),
        ])
        _, log = self._run(path)
        self.assertFalse(Family.objects.exists())
        self.assertIn("الصف: 2 | رقم الجوال فارغ", log)
        self.assertIn("الصف: 3 | رقم الجوال «059111» غير صالح", log)
        self.assertIn("الصف: 4 | رقم الجوال «01234567890» غير صالح", log)

    def test_sub_sheet_row_with_unknown_or_rejected_family_is_skipped(self):
        path = self._workbook(
            [self._main_row(111111111, "0591111111"), self._main_row(222222222, None)],
            sheets={
                "الايتام": (
                    ["م", "اسم_اليتيم", "هوية_اليتيم", "تاريخ الميلاد", "هوية_ولي_الامر", "اسم_ولي_الامر"],
                    [
                        [1, "يتيم أ", 400000001, date(2015, 1, 1), 999999999, "x"],
                        [2, "يتيم ب", 400000002, date(2015, 1, 1), 222222222, "x"],
                        [3, "يتيم ج", 400000003, date(2015, 1, 1), 111111111, "x"],
                    ],
                )
            },
        )
        _, log = self._run(path)
        self.assertEqual(FamilyMember.objects.count(), 1)
        self.assertIn("الشيت: الايتام | الصف: 2 | لا توجد أسرة مستوردة", log)
        self.assertIn("الشيت: الايتام | الصف: 3 | لا توجد أسرة مستوردة", log)

    def test_dry_run_saves_nothing_but_writes_log(self):
        path = self._workbook([self._main_row(111111111, "0591111111")])
        out, log = self._run(path, "--dry-run")
        self.assertFalse(Family.objects.exists())
        self.assertIn("لم يُحفظ أي شيء", out)
        self.assertIn("الأسر المستوردة: 1", log)

    def test_missing_or_invalid_file_raises_command_error(self):
        with self.assertRaises(CommandError):
            call_command("import_excel", os.path.join(self.tmp.name, "missing.xlsx"))
        bad = os.path.join(self.tmp.name, "bad.xlsx")
        with open(bad, "w", encoding="utf-8", newline="\n") as handle:
            handle.write("not an excel file")
        with self.assertRaises(CommandError):
            call_command("import_excel", bad)
        self.assertFalse(Family.objects.exists())
        self.assertFalse(os.path.exists(self.log_dir))

    # ---------------------------------------------------------------- success
    def test_mobile_normalisation_and_shared_mobile(self):
        path = self._workbook([
            self._main_row(111111111, 591234567),
            self._main_row(222222222, 591234567.0),
            self._main_row(333333333, "0597654321", **{"جوال_2": "\u200f\u202a0591112222\u202c"}),
        ])
        self._run(path)
        self.assertEqual(Family.objects.get(head_national_id="111111111").mobile_1, "0591234567")
        self.assertEqual(Family.objects.get(head_national_id="222222222").mobile_1, "0591234567")
        third = Family.objects.get(head_national_id="333333333")
        self.assertEqual(third.mobile_1, "0597654321")
        self.assertEqual(third.mobile_2, "0591112222")

    def test_fields_imported_as_is_with_lookup_warnings_and_sub_sheets(self):
        path = self._workbook(
            [
                self._main_row(
                    111111111, "0591111111",
                    **{"الحالة_الاجتماعية": "ارمل/ة", "هوية_الزوج": 500000001, "اسم_الزوج": "زوجة وهمية"},
                ),
                self._main_row(
                    222222222, "0592222222",
                    **{"وضع_السكن": "قيمة غير معروفة", "هوية_الزوج": "نص", "عدد_الافراد": 7},
                ),
            ],
            sheets={
                "الايتام": (
                    ["م", "اسم_اليتيم", "هوية_اليتيم", "تاريخ الميلاد", "هوية_ولي_الامر", "اسم_ولي_الامر"],
                    [[1, "يتيم وهمي", 400000001, datetime(2016, 5, 4), 111111111, "x"], [2, None, None, None, None, None]],
                ),
                "الشهداء": (
                    ["م", "اسم_الشهيد", "هوية_الشهيد", "تاريخ_الاستشهاد", "هوية_رب_الاسرة", "اسم_رب_الاسرة"],
                    [
                        [1, "زوجة وهمية", 500000001, "17/12/2023", 111111111, "x"],
                        [2, "شهيد وهمي", 400000009, "2025\\10\\28", 222222222, "x"],
                        [3, "شهيد آخر", 400000010, "202509/15", 222222222, "x"],
                    ],
                ),
            },
        )
        _, log = self._run(path)
        first = Family.objects.get(head_national_id="111111111")
        self.assertEqual(first.marital_status.code, "widowed")
        self.assertEqual(first.head_gender.code, "male")
        self.assertEqual(first.housing_status.code, "tent")
        self.assertTrue(first.spouse_is_martyr)
        self.assertEqual(first.spouse_martyrdom_date, date(2023, 12, 17))
        orphan = first.members.get()
        self.assertTrue(orphan.is_orphan)
        self.assertEqual(orphan.birth_date, date(2016, 5, 4))

        second = Family.objects.get(head_national_id="222222222")
        self.assertIsNone(second.housing_status)
        self.assertIsNone(second.spouse_national_id)
        self.assertEqual(second.family_size, 7)
        martyrs = {m.national_id: m for m in second.members.all()}
        self.assertEqual(martyrs["400000009"].martyrdom_date, date(2025, 10, 28))
        self.assertIsNone(martyrs["400000010"].martyrdom_date)
        self.assertIn("قيمة وضع السكن «قيمة غير معروفة» غير موجودة", log)
        self.assertIn("هوية الزوج/ة «نص» ليست 9 أرقام", log)
        self.assertIn("التاريخ «202509/15» غير مفهوم", log)

    def test_rerun_creates_no_duplicates(self):
        path = self._workbook(
            [self._main_row(111111111, "0591111111")],
            sheets={
                "الايتام": (
                    ["م", "اسم_اليتيم", "هوية_اليتيم", "تاريخ الميلاد", "هوية_ولي_الامر", "اسم_ولي_الامر"],
                    [[1, "يتيم وهمي", 400000001, date(2016, 5, 4), 111111111, "x"]],
                )
            },
        )
        self._run(path)
        out, log = self._run(path)
        self.assertEqual(Family.objects.count(), 1)
        self.assertEqual(FamilyMember.objects.count(), 1)
        self.assertIn("الأسرة 111111111 موجودة مسبقاً", log)
        self.assertIn("الأسر المستوردة: 0", out)

    def test_log_file_name_and_summary(self):
        import re as regex

        path = self._workbook([self._main_row(111111111, "0591111111"), self._main_row(None, "0592222222")])
        out, _ = self._run(path)
        logs = os.listdir(self.log_dir)
        self.assertEqual(len(logs), 1)
        self.assertRegex(logs[0], regex.compile(r"^import_\d{8}_\d{6}\.log$"))
        self.assertIn("الأسر المستوردة: 1", out)
        self.assertIn("الصفوف المرفوضة: 1", out)
        self.assertIn("التحذيرات: 0", out)
        self.assertIn(os.path.join(self.log_dir, logs[0]), out)

    def test_family_whose_head_is_listed_as_martyr_is_skipped_entirely(self):
        path = self._workbook(
            [self._main_row(111111111, "0591111111"), self._main_row(222222222, "0592222222")],
            sheets={
                "الايتام": (
                    ["م", "اسم_اليتيم", "هوية_اليتيم", "تاريخ الميلاد", "هوية_ولي_الامر", "اسم_ولي_الامر"],
                    [[1, "يتيم وهمي", 400000001, date(2016, 5, 4), 111111111, "x"]],
                ),
                "الشهداء": (
                    ["م", "اسم_الشهيد", "هوية_الشهيد", "تاريخ_الاستشهاد", "هوية_رب_الاسرة", "اسم_رب_الاسرة"],
                    [[1, "رب أسرة وهمي", 111111111, date(2024, 1, 1), 111111111, "x"]],
                ),
            },
        )
        _, log = self._run(path)
        self.assertEqual(list(Family.objects.values_list("head_national_id", flat=True)), ["222222222"])
        self.assertFalse(FamilyMember.objects.exists())
        self.assertIn("الشيت: الاساسي | الصف: 2 | رب الأسرة 111111111 مسجل في شيت «الشهداء» الصف 2", log)
        self.assertIn("الشيت: الايتام | الصف: 2 | الأسرة 111111111 مستبعدة كاملة", log)
        self.assertIn("الشيت: الشهداء | الصف: 2 | الأسرة 111111111 مستبعدة كاملة", log)


class HeadBirthDateAmendmentTests(TestCase):
    """TASK-29 (amendment 4): head-of-family birth date (failure cases first)."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="129000001",
            head_full_name="وسيم نادر فهد سالم",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591290001",
            family_size=3,
            housing_status=self.housing_tent,
            spouse_national_id="229000001",
            spouse_full_name="هبة وسيم",
        )
        self.review_url = reverse("review")
        self.staff_user = get_user_model().objects.create_user(
            username="birth_date_admin", password="StrongPassword123!", is_staff=True
        )

    def _login_beneficiary(self):
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def _review_payload(self, **overrides):
        data = {
            "head_full_name": "وسيم نادر فهد سالم",
            "head_gender": str(self.gender_male.id),
            "head_birth_date": "1984-09-14",
            "marital_status": str(self.marital_married.id),
            "mobile_1": "0591290001",
            "mobile_2": "",
            "family_size": "3",
            "male_children_count": "1",
            "female_children_count": "0",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "229000001",
            "spouse_full_name": "هبة وسيم",
            "member_count": "0",
        }
        data.update(overrides)
        return data

    def _admin_payload(self, **overrides):
        data = {
            "head_national_id": "129000002",
            "mobile_1": "0591290002",
        }
        data.update(overrides)
        return data

    # --- Failure cases first ---

    def test_tc_f54_review_rejects_empty_head_birth_date(self):
        self._login_beneficiary()
        res = self.client.post(self.review_url, self._review_payload(head_birth_date=""))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "أدخل تاريخ ميلاد رب الأسرة.")
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    def test_tc_f54_empty_birth_date_does_not_update_existing_request(self):
        self._login_beneficiary()
        self.client.post(self.review_url, self._review_payload())
        res = self.client.post(
            self.review_url,
            self._review_payload(head_birth_date="", head_full_name="اسم جديد لا يحفظ"),
        )
        self.assertEqual(res.status_code, 200)
        req = UpdateRequest.objects.get(family=self.family)
        self.assertEqual(req.head_full_name, "وسيم نادر فهد سالم")
        self.assertEqual(req.head_birth_date, date(1984, 9, 14))

    def test_tc_f55_review_rejects_future_head_birth_date(self):
        self._login_beneficiary()
        future = (date.today() + timedelta(days=1)).isoformat()
        res = self.client.post(self.review_url, self._review_payload(head_birth_date=future))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "تاريخ ميلاد رب الأسرة بعد تاريخ اليوم. أدخل التاريخ الصحيح.")
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    def test_tc_f55_admin_create_and_update_reject_future_head_birth_date(self):
        self.client.force_login(self.staff_user)
        future = (date.today() + timedelta(days=1)).isoformat()
        res_create = self.client.post(
            reverse("dashboard_family_create"), self._admin_payload(head_birth_date=future)
        )
        self.assertFalse(res_create.json()["ok"])
        self.assertIn("تاريخ ميلاد رب الأسرة", " ".join(res_create.json()["errors"]))
        self.assertFalse(Family.objects.filter(head_national_id="129000002").exists())

        res_update = self.client.post(
            reverse("dashboard_family_update", kwargs={"family_id": self.family.id}),
            self._admin_payload(
                head_national_id=self.family.head_national_id,
                mobile_1=self.family.mobile_1,
                head_birth_date=future,
            ),
        )
        self.assertFalse(res_update.json()["ok"])
        self.family.refresh_from_db()
        self.assertIsNone(self.family.head_birth_date)

    def test_tc_f56_review_rejects_invalid_head_birth_date(self):
        self._login_beneficiary()
        for bad_value in ["not-a-date", "2020-13-40", "14/09/1984"]:
            res = self.client.post(
                self.review_url, self._review_payload(head_birth_date=bad_value)
            )
            self.assertEqual(res.status_code, 200)
            self.assertContains(
                res, "تاريخ ميلاد رب الأسرة غير مكتمل. أدخل اليوم والشهر والسنة."
            )
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    # --- Success cases ---

    def test_tc_s44_review_saves_birth_date_to_request_only(self):
        self._login_beneficiary()
        res = self.client.post(
            self.review_url, self._review_payload(head_birth_date=date.today().isoformat())
        )
        self.assertRedirects(res, self.review_url)
        req = UpdateRequest.objects.get(family=self.family)
        self.assertEqual(req.head_birth_date, date.today())
        self.family.refresh_from_db()
        self.assertIsNone(self.family.head_birth_date)

        get_res = self.client.get(self.review_url)
        self.assertContains(get_res, 'id="head_birth_date"')
        self.assertContains(get_res, f'value="{date.today().isoformat()}"')

    def test_tc_s45_request_diff_shows_birth_date_and_approve_copies_it(self):
        self._login_beneficiary()
        self.client.post(self.review_url, self._review_payload())
        req = UpdateRequest.objects.get(family=self.family)

        self.client.force_login(self.staff_user)
        detail = self.client.get(
            reverse("dashboard_request_detail", kwargs={"request_id": req.id})
        ).json()["request"]
        self.assertEqual(detail["head_birth_date"], "1984-09-14")
        change = detail["diff"]["family_changes"]["head_birth_date"]
        self.assertEqual(change["old_display"], "-")
        self.assertEqual(change["new_display"], "1984-09-14")

        res = self.client.post(
            reverse("dashboard_request_approve", kwargs={"request_id": req.id})
        )
        self.assertTrue(res.json()["ok"])
        self.family.refresh_from_db()
        self.assertEqual(self.family.head_birth_date, date(1984, 9, 14))

    def test_tc_s45_unchanged_birth_date_not_in_diff(self):
        self.family.head_birth_date = date(1984, 9, 14)
        self.family.save()
        self._login_beneficiary()
        self.client.post(self.review_url, self._review_payload())
        req = UpdateRequest.objects.get(family=self.family)
        diff = build_request_diff(self.family, req)
        self.assertNotIn("head_birth_date", diff["family_changes"])

    def test_tc_s46_admin_create_and_update_with_optional_birth_date(self):
        self.client.force_login(self.staff_user)
        res_empty = self.client.post(
            reverse("dashboard_family_create"), self._admin_payload(head_birth_date="")
        )
        self.assertTrue(res_empty.json()["ok"])
        created = Family.objects.get(head_national_id="129000002")
        self.assertIsNone(created.head_birth_date)
        detail_url = reverse("dashboard_family_detail", kwargs={"family_id": created.id})
        self.assertEqual(self.client.get(detail_url).json()["family"]["head_birth_date"], "")

        res_filled = self.client.post(
            reverse("dashboard_family_update", kwargs={"family_id": created.id}),
            self._admin_payload(head_birth_date="1975-02-20"),
        )
        self.assertTrue(res_filled.json()["ok"])
        created.refresh_from_db()
        self.assertEqual(created.head_birth_date, date(1975, 2, 20))
        self.assertEqual(
            self.client.get(detail_url).json()["family"]["head_birth_date"], "1975-02-20"
        )

        res_cleared = self.client.post(
            reverse("dashboard_family_update", kwargs={"family_id": created.id}),
            self._admin_payload(head_birth_date=""),
        )
        self.assertTrue(res_cleared.json()["ok"])
        created.refresh_from_db()
        self.assertIsNone(created.head_birth_date)


TEST_CONTACT_PHONE = "0590000000"


class BeneficiaryUiAmendmentTests(TestCase):
    """TASK-38 (amendment 6): beneficiary instructions, header, footer and contact phone."""

    ORG_NAME = "إغاثية المشاهرة"
    MULTI_WIFE_LOGIN_TEXT = "إذا كان الزوج متزوجاً بأكثر من زوجة"

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="138000001",
            head_full_name="سامر عادل منير خالد",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591380001",
            family_size=3,
            housing_status=self.housing_tent,
            spouse_national_id="238000001",
            spouse_full_name="رنا سامر",
        )
        self.login_url = reverse("login")
        self.review_url = reverse("review")

    def _login_beneficiary(self):
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def _set_request_status(self, status):
        UpdateRequest.objects.create(
            family=self.family,
            head_full_name=self.family.head_full_name,
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1=self.family.mobile_1,
            family_size=self.family.family_size,
            housing_status=self.housing_tent,
            status=status,
        )

    @staticmethod
    def _instructions_open(html):
        start = html.index('id="review-instructions"')
        return " open>" in html[start:html.index(">", start) + 1]

    # --- Failure cases first ---

    @override_settings(ADMIN_CONTACT_PHONE="")
    def test_tc_f71_empty_contact_phone_hides_contact_line(self):
        res = self.client.get(self.login_url)
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, 'id="admin-contact"')
        self.assertNotContains(res, 'id="site-footer"')
        self.assertNotContains(res, "على الرقم الموجود أسفل الصفحة")

        self._set_request_status(UpdateRequest.Status.APPROVED)
        self._login_beneficiary()
        res = self.client.get(self.review_url)
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, 'id="admin-contact"')
        self.assertContains(res, 'id="approved-banner"')
        self.assertNotContains(res, 'class="contact-phone"')

    @override_settings(ADMIN_CONTACT_PHONE=TEST_CONTACT_PHONE)
    def test_tc_f72_dashboard_pages_have_no_beneficiary_header_or_footer(self):
        res = self.client.get(reverse("dashboard_login"))
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, 'id="site-header"')
        self.assertNotContains(res, 'id="site-footer"')
        self.assertNotContains(res, TEST_CONTACT_PHONE)

        staff = get_user_model().objects.create_user(
            username="ui_admin", password="StrongPassword123!", is_staff=True
        )
        self.client.force_login(staff)
        res = self.client.get(reverse("dashboard_home"))
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, 'id="site-header"')
        self.assertNotContains(res, 'id="site-footer"')
        self.assertNotContains(res, TEST_CONTACT_PHONE)

    # --- Success cases ---

    @override_settings(ADMIN_CONTACT_PHONE=TEST_CONTACT_PHONE)
    def test_tc_s55_login_page_shows_header_instructions_and_phone(self):
        res = self.client.get(self.login_url)
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'id="site-header"')
        self.assertContains(res, self.ORG_NAME)
        self.assertContains(res, 'id="login-instructions"')
        self.assertContains(res, self.MULTI_WIFE_LOGIN_TEXT)
        self.assertContains(res, "على الرقم الموجود أسفل الصفحة")
        self.assertContains(res, 'id="admin-contact"')
        self.assertContains(res, TEST_CONTACT_PHONE)

    @override_settings(ADMIN_CONTACT_PHONE=TEST_CONTACT_PHONE)
    def test_tc_s56_review_page_shows_instructions_hints_and_phone_in_all_states(self):
        self._login_beneficiary()
        # None: the summary is not rendered (approved requests are read-only).
        expected_open = {
            "not_submitted": True,
            UpdateRequest.Status.PENDING: False,
            UpdateRequest.Status.APPROVED: None,
            UpdateRequest.Status.REJECTED: True,
        }
        for status, should_be_open in expected_open.items():
            with self.subTest(status=status):
                UpdateRequest.objects.filter(family=self.family).delete()
                if status != "not_submitted":
                    self._set_request_status(status)
                res = self.client.get(self.review_url)
                self.assertEqual(res.status_code, 200)
                html = res.content.decode()
                self.assertIn(self.ORG_NAME, html)
                for element_id in (
                    "spouse-hint",
                    "members-hint",
                    "mobile-1-hint",
                    "admin-contact",
                ):
                    self.assertIn(f'id="{element_id}"', html)
                self.assertIn(TEST_CONTACT_PHONE, html)
                if should_be_open is None:
                    self.assertNotIn('id="review-instructions"', html)
                else:
                    self.assertEqual(self._instructions_open(html), should_be_open)
                if status == UpdateRequest.Status.APPROVED:
                    banner_start = html.index('id="approved-banner"')
                    banner = html[banner_start:html.index("</div>", banner_start)]
                    self.assertIn(TEST_CONTACT_PHONE, banner)
                else:
                    self.assertNotIn('id="approved-banner"', html)

    @override_settings(ADMIN_CONTACT_PHONE=TEST_CONTACT_PHONE)
    def test_tc_s56_review_save_still_works(self):
        self._login_beneficiary()
        res = self.client.post(
            self.review_url,
            {
                "head_full_name": "سامر عادل منير خالد",
                "head_gender": str(self.gender_male.id),
                "head_birth_date": "1985-03-02",
                "marital_status": str(self.marital_married.id),
                "mobile_1": "0591380001",
                "mobile_2": "",
                "family_size": "3",
                "male_children_count": "1",
                "female_children_count": "0",
                "housing_status": str(self.housing_tent.id),
                "spouse_national_id": "238000001",
                "spouse_full_name": "رنا سامر",
                "member_count": "0",
            },
        )
        self.assertRedirects(res, self.review_url)
        self.assertTrue(
            UpdateRequest.objects.filter(
                family=self.family, status=UpdateRequest.Status.PENDING
            ).exists()
        )


class SessionIdleTimeoutTests(TestCase):
    """TASK-31 (amendment 5, 5.1): session lifetime and no-store cache headers."""

    def setUp(self):
        self.family = Family.objects.create(
            head_national_id="131000001",
            head_full_name="سامي خالد منير يوسف",
            head_gender=Gender.objects.get(code="male"),
            marital_status=MaritalStatus.objects.get(code="married"),
            mobile_1="0591310001",
            family_size=2,
            housing_status=HousingStatus.objects.get(code="tent"),
        )
        self.staff = get_user_model().objects.create_user(
            username="timeout_admin", password="StrongPassword123!", is_staff=True
        )
        self.review_url = reverse("review")
        self.dashboard_url = reverse("dashboard_home")

    def _beneficiary_login(self):
        return self.client.post(
            reverse("login"),
            {"national_id": "131000001", "mobile_last4": "0001"},
        )

    def _staff_login(self):
        return self.client.post(
            reverse("dashboard_login"),
            {"username": "timeout_admin", "password": "StrongPassword123!"},
        )

    # --- Failure cases first ---

    def test_tc_f57_beneficiary_idle_over_30_minutes_is_logged_out(self):
        start = 1_000_000.0
        with patch("beneficiaries.middleware.time.time", return_value=start):
            self._beneficiary_login()
            self.assertEqual(self.client.get(self.review_url).status_code, 200)
        with patch("beneficiaries.middleware.time.time", return_value=start + 31 * 60):
            res = self.client.get(self.review_url, follow=True)
        self.assertRedirects(res, reverse("login"))
        self.assertContains(res, SESSION_EXPIRED_MESSAGE)
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)
        # The session stays ended afterwards.
        with patch("beneficiaries.middleware.time.time", return_value=start + 32 * 60):
            self.assertRedirects(self.client.get(self.review_url), reverse("login"))

    def test_tc_f58_staff_idle_over_8_hours_is_logged_out(self):
        start = 1_000_000.0
        with patch("beneficiaries.middleware.time.time", return_value=start):
            self._staff_login()
            self.assertEqual(self.client.get(self.dashboard_url).status_code, 200)
        with patch("beneficiaries.middleware.time.time", return_value=start + 8 * 3600 + 60):
            res = self.client.get(reverse("dashboard_requests"))
        self.assertEqual(res.status_code, 302)
        self.assertTrue(res["Location"].startswith(reverse("dashboard_login")))
        res = self.client.get(res["Location"])
        self.assertContains(res, SESSION_EXPIRED_MESSAGE)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_staff_idle_under_8_hours_stays_signed_in(self):
        start = 1_000_000.0
        with patch("beneficiaries.middleware.time.time", return_value=start):
            self._staff_login()
            self.client.get(self.dashboard_url)
        with patch("beneficiaries.middleware.time.time", return_value=start + 7 * 3600):
            self.assertEqual(self.client.get(self.dashboard_url).status_code, 200)

    def test_tc_f59_session_cookie_has_no_expiry(self):
        res = self._beneficiary_login()
        cookie = res.cookies[settings.SESSION_COOKIE_NAME]
        self.assertEqual(cookie["expires"], "")
        self.assertEqual(cookie["max-age"], "")

        self.client = Client()
        res = self._staff_login()
        cookie = res.cookies[settings.SESSION_COOKIE_NAME]
        self.assertEqual(cookie["expires"], "")
        self.assertEqual(cookie["max-age"], "")

    def test_tc_f60_review_and_dashboard_responses_are_no_store(self):
        self._beneficiary_login()
        res = self.client.get(self.review_url)
        self.assertEqual(res.status_code, 200)
        self.assertIn("no-store", res["Cache-Control"])

        self.client = Client()
        self._staff_login()
        res = self.client.get(self.dashboard_url)
        self.assertEqual(res.status_code, 200)
        self.assertIn("no-store", res["Cache-Control"])
        request = UpdateRequest.objects.create(
            family=self.family,
            head_full_name=self.family.head_full_name,
            head_gender=self.family.head_gender,
            marital_status=self.family.marital_status,
            mobile_1=self.family.mobile_1,
            family_size=self.family.family_size,
            housing_status=self.family.housing_status,
        )
        res = self.client.get(
            reverse("dashboard_request_detail", args=[request.id])
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Content-Type"], "application/json")
        self.assertIn("no-store", res["Cache-Control"])
        # Redirects to the login page after logout are not cached either.
        self.assertIn("no-store", self.client.post(reverse("dashboard_logout"))["Cache-Control"])

    def test_beneficiary_login_page_is_not_affected_by_no_store(self):
        res = self.client.get(reverse("login"))
        self.assertNotIn("no-store", res.get("Cache-Control", ""))

    # --- Success cases ---

    def test_tc_s48_activity_every_20_minutes_keeps_session_alive(self):
        start = 1_000_000.0
        with patch("beneficiaries.middleware.time.time", return_value=start):
            self._beneficiary_login()
        for step in range(1, 5):
            with patch(
                "beneficiaries.middleware.time.time", return_value=start + step * 20 * 60
            ):
                res = self.client.get(self.review_url)
            self.assertEqual(res.status_code, 200)
        self.assertEqual(self.client.session[SESSION_FAMILY_KEY], self.family.id)


class SessionSeparationAndLogoutTests(TestCase):
    """TASK-32 (amendment 5, 5.2): session key rotation, separate sessions, POST-only logout."""

    def setUp(self):
        self.family = Family.objects.create(
            head_national_id="132000001",
            head_full_name="رامي خالد منير يوسف",
            head_gender=Gender.objects.get(code="male"),
            marital_status=MaritalStatus.objects.get(code="married"),
            mobile_1="0591320001",
            family_size=2,
            housing_status=HousingStatus.objects.get(code="tent"),
        )
        self.staff = get_user_model().objects.create_user(
            username="separation_admin", password="StrongPassword123!", is_staff=True
        )
        self.review_url = reverse("review")
        self.dashboard_url = reverse("dashboard_home")

    def _beneficiary_login(self):
        return self.client.post(
            reverse("login"),
            {"national_id": "132000001", "mobile_last4": "0001"},
        )

    def _staff_login(self):
        return self.client.post(
            reverse("dashboard_login"),
            {"username": "separation_admin", "password": "StrongPassword123!"},
        )

    def _session_key(self):
        return self.client.cookies[settings.SESSION_COOKIE_NAME].value

    # --- Failure cases first ---

    def test_tc_f61_beneficiary_login_rotates_session_key(self):
        session = self.client.session
        session["pre_login_marker"] = "x"
        session.save()
        key_before = self._session_key()

        self.assertRedirects(self._beneficiary_login(), self.review_url)
        self.assertNotEqual(self._session_key(), key_before)
        self.assertNotIn("pre_login_marker", self.client.session)
        self.assertEqual(self.client.session[SESSION_FAMILY_KEY], self.family.id)

    def test_tc_f62_beneficiary_login_ends_staff_session(self):
        self._staff_login()
        self.assertEqual(self.client.get(self.dashboard_url).status_code, 200)

        self._beneficiary_login()
        res = self.client.get(self.dashboard_url)
        self.assertEqual(res.status_code, 302)
        self.assertTrue(res["Location"].startswith(reverse("dashboard_login")))
        self.assertEqual(self.client.get(self.review_url).status_code, 200)

    def test_tc_f62_staff_login_ends_beneficiary_session(self):
        self._beneficiary_login()
        self.assertEqual(self.client.get(self.review_url).status_code, 200)

        self._staff_login()
        self.assertRedirects(self.client.get(self.review_url), reverse("login"))
        self.assertNotIn(SESSION_FAMILY_KEY, self.client.session)
        self.assertEqual(self.client.get(self.dashboard_url).status_code, 200)

    def test_tc_f63_get_logout_is_rejected_and_keeps_session(self):
        self._beneficiary_login()
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertEqual(self.client.get(self.review_url).status_code, 200)

        self.client = Client()
        self._staff_login()
        self.assertEqual(self.client.get(reverse("dashboard_logout")).status_code, 405)
        self.assertEqual(self.client.get(self.dashboard_url).status_code, 200)

    # --- Success cases ---

    def test_tc_s49_post_logout_ends_session(self):
        self._beneficiary_login()
        self.assertRedirects(self.client.post(reverse("logout")), reverse("login"))
        self.assertRedirects(self.client.get(self.review_url), reverse("login"))

        self._staff_login()
        self.assertRedirects(
            self.client.post(reverse("dashboard_logout")),
            reverse("dashboard_login"),
            fetch_redirect_response=False,
        )
        res = self.client.get(self.dashboard_url)
        self.assertEqual(res.status_code, 302)
        self.assertTrue(res["Location"].startswith(reverse("dashboard_login")))


class InputLimitsTests(TestCase):
    """TASK-33 (amendment 5, 5.3): member card count and field length limits."""

    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.gender_female = Gender.objects.get(code="female")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.special_case = SpecialCaseType.objects.filter(is_active=True).first()
        self.family = Family.objects.create(
            head_national_id="133000001",
            head_full_name="سامي خالد يوسف نصر",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591330001",
            family_size=40,
            housing_status=self.housing_tent,
            spouse_national_id="233000001",
            spouse_full_name="رنا سامي",
        )
        self.review_url = reverse("review")
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def _payload(self, **overrides):
        data = {
            "head_full_name": "سامي خالد يوسف نصر",
            "head_gender": str(self.gender_male.id),
            "head_birth_date": "1980-01-01",
            "marital_status": str(self.marital_married.id),
            "mobile_1": "0591330001",
            "mobile_2": "",
            "family_size": "40",
            "male_children_count": "0",
            "female_children_count": "0",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "233000001",
            "spouse_full_name": "رنا سامي",
            "member_count": "0",
        }
        data.update(overrides)
        return data

    def _members(self, count, name="ليان سامي خالد"):
        data = {"member_count": str(count)}
        for idx in range(count):
            data.update(
                {
                    f"member_{idx}_full_name": name,
                    f"member_{idx}_national_id": f"3330{idx:05d}",
                    f"member_{idx}_gender": str(self.gender_female.id),
                    f"member_{idx}_is_special_case": "on",
                    f"member_{idx}_special_case_type": str(self.special_case.id),
                }
            )
        return data

    def _staff_client(self):
        staff = get_user_model().objects.create_user(
            username="limits_admin", password="StrongPassword123!", is_staff=True
        )
        client = Client()
        client.force_login(staff)
        return client

    # --- Failure cases first ---

    def test_tc_f64_member_count_over_30_is_rejected_before_parsing_cards(self):
        for count in ("31", "20000"):
            with self.subTest(member_count=count):
                with patch("beneficiaries.services._parse_member_card") as parse_card:
                    res = self.client.post(
                        self.review_url, self._payload(member_count=count)
                    )
                self.assertEqual(res.status_code, 200)
                self.assertContains(res, "لا يمكن إضافة أكثر من 30 فرداً في الطلب.")
                parse_card.assert_not_called()
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    def test_tc_f65_names_over_150_chars_are_rejected(self):
        long_name = "ا" * 151
        cases = [
            (
                {"head_full_name": long_name},
                "اسم رب الأسرة أطول من المسموح. اختصره إلى 150 حرفاً أو أقل.",
            ),
            (
                {"spouse_full_name": long_name},
                "اسم الزوج/الزوجة أطول من المسموح. اختصره إلى 150 حرفاً أو أقل.",
            ),
            (
                self._members(1, name=long_name),
                "اسم الفرد أطول من المسموح. اختصره إلى 150 حرفاً أو أقل.",
            ),
        ]
        for overrides, message in cases:
            with self.subTest(message=message):
                res = self.client.post(self.review_url, self._payload(**overrides))
                self.assertEqual(res.status_code, 200)
                self.assertContains(res, message)
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

        client = self._staff_client()
        create_url = reverse("dashboard_family_create")
        update_url = reverse("dashboard_family_update", args=[self.family.id])
        for field in ("head_full_name", "spouse_full_name"):
            for url in (create_url, update_url):
                with self.subTest(field=field, url=url):
                    res = client.post(
                        url,
                        {
                            "head_national_id": "133000099" if url == create_url else "133000001",
                            "mobile_1": "0591330099",
                            field: long_name,
                        },
                    )
                    self.assertEqual(res.status_code, 400)
                    self.assertIn("يجب ألا يزيد عن 150 حرفاً", " ".join(res.json()["errors"]))
        self.assertFalse(Family.objects.filter(head_national_id="133000099").exists())

    def test_tc_f66_notes_over_1000_chars_are_rejected(self):
        long_notes = "ن" * 1001
        members = self._members(1)
        members["member_0_special_case_notes"] = long_notes
        res = self.client.post(self.review_url, self._payload(**members))
        self.assertContains(
            res, "وصف الحالة الخاصة أطول من المسموح. اختصره إلى 1000 حرفاً أو أقل."
        )

        res = self.client.post(
            self.review_url,
            self._payload(
                head_is_special_case="on",
                head_special_case_type=str(self.special_case.id),
                head_special_case_notes=long_notes,
            ),
        )
        self.assertContains(
            res,
            "وصف الحالة الخاصة لرب الأسرة أطول من المسموح. اختصره إلى 1000 حرفاً أو أقل.",
        )
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

        client = self._staff_client()
        res = client.post(
            reverse("dashboard_family_update", args=[self.family.id]),
            {
                "head_national_id": "133000001",
                "mobile_1": "0591330001",
                "head_is_injured": "on",
                "head_injury_notes": long_notes,
            },
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("وصف إصابة رب الأسرة: يجب ألا يزيد عن 1000 حرفاً.", res.json()["errors"])

        update_request = UpdateRequest.objects.create(
            family=self.family,
            head_full_name=self.family.head_full_name,
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1=self.family.mobile_1,
            family_size=self.family.family_size,
            housing_status=self.housing_tent,
        )
        res = client.post(
            reverse("dashboard_request_reject", args=[update_request.id]),
            {"rejection_note": long_notes},
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn("ملاحظة الرفض يجب ألا تزيد عن 1000 حرفاً.", res.json()["errors"])
        update_request.refresh_from_db()
        self.assertEqual(update_request.status, UpdateRequest.Status.PENDING)

    # --- Success cases ---

    def test_tc_s50_30_cards_and_150_char_names_are_saved(self):
        name = "ا" * 150
        payload = self._payload(head_full_name=name, spouse_full_name=name)
        payload.update(self._members(30, name=name))
        res = self.client.post(self.review_url, payload)
        self.assertRedirects(res, self.review_url)
        update_request = UpdateRequest.objects.get(family=self.family)
        self.assertEqual(update_request.members.count(), 30)
        self.assertEqual(update_request.head_full_name, name)

    def test_review_page_has_maxlength_attributes(self):
        res = self.client.get(self.review_url)
        self.assertContains(res, 'maxlength="150"')
        self.assertContains(res, 'maxlength="1000"')


class DjangoAdminDisabledTests(TestCase):
    """TASK-34 (amendment 5, 5.4): the default Django admin (/admin/) is disabled."""

    def setUp(self):
        self.staff = get_user_model().objects.create_user(
            username="no_django_admin", password="StrongPassword123!", is_staff=True
        )

    # --- Failure cases first ---

    def test_tc_f67_admin_urls_return_404(self):
        for url in ("/admin/", "/admin/login/"):
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_tc_f67_admin_login_post_returns_404(self):
        res = self.client.post(
            "/admin/login/",
            {"username": "no_django_admin", "password": "StrongPassword123!"},
        )
        self.assertEqual(res.status_code, 404)
        self.assertNotIn("_auth_user_id", self.client.session)

    # --- Success cases ---

    def test_tc_s51_dashboard_and_settings_still_work(self):
        res = self.client.post(
            reverse("dashboard_login"),
            {"username": "no_django_admin", "password": "StrongPassword123!"},
        )
        self.assertRedirects(res, reverse("dashboard_home"))
        self.assertEqual(self.client.get(reverse("dashboard_home")).status_code, 200)
        self.assertEqual(self.client.get(reverse("dashboard_settings")).status_code, 200)


class SecurityHeadersTests(TestCase):
    """TASK-36: HSTS, CSP with script nonces, and quote escaping (TC-F70, TC-S53)."""

    SETTINGS_PATH = ProductionSettingsTests.SETTINGS_PATH
    TEMPLATES_DIR = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "templates", "beneficiaries"
    )

    def _production_settings(self):
        import runpy

        env = {
            "DJANGO_DEBUG": "False",
            "DJANGO_SECRET_KEY": "test-only-" + "x" * 50,
            "DJANGO_ALLOWED_HOSTS": "testserver",
        }
        with patch.dict(os.environ, env):
            return runpy.run_path(self.SETTINGS_PATH)

    def _production_overrides(self):
        loaded = self._production_settings()
        return override_settings(
            SECURE_CSP=loaded["SECURE_CSP"],
            SECURE_HSTS_SECONDS=loaded["SECURE_HSTS_SECONDS"],
            SECURE_HSTS_INCLUDE_SUBDOMAINS=loaded["SECURE_HSTS_INCLUDE_SUBDOMAINS"],
        )

    def _staff_client(self):
        get_user_model().objects.create_user(
            username="csp_staff", password="CspStaffPass123!", is_staff=True
        )
        client = Client()
        client.login(username="csp_staff", password="CspStaffPass123!")
        return client

    # --- Failure cases ---

    def test_tc_f70_quote_in_lookup_name_is_escaped_in_settings_page(self):
        HousingStatus.objects.create(code="quote_test", name_ar='خيمة "كبيرة" \'مؤقتة\'')
        response = self._staff_client().get(reverse("dashboard_settings"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-name="خيمة &quot;كبيرة&quot; &#x27;مؤقتة&#x27;"')
        self.assertNotContains(response, 'خيمة "كبيرة"')

    def test_tc_f70_escape_html_function_escapes_quotes(self):
        path = os.path.join(self.TEMPLATES_DIR, "dashboard", "settings.html")
        with open(path, encoding="utf-8") as handle:
            source = handle.read()
        start = source.index("function escapeHtml(")
        body = source[start : source.index("\n    }", start)]
        self.assertIn('.replace(/"/g, "&quot;")', body)
        self.assertIn(".replace(/'/g, \"&#39;\")", body)
        self.assertIn('.replace(/&/g, "&amp;")', body)
        self.assertNotIn("innerHTML", body)

    def test_development_sends_no_csp_header(self):
        response = self.client.get(reverse("login"))
        self.assertNotIn("Content-Security-Policy", response.headers)

    def test_every_inline_script_carries_the_nonce(self):
        import re

        for root, _dirs, files in os.walk(self.TEMPLATES_DIR):
            for name in files:
                with open(os.path.join(root, name), encoding="utf-8") as handle:
                    for tag in re.findall(r"<script[^>]*>", handle.read()):
                        self.assertEqual(tag, '<script nonce="{{ csp_nonce }}">', name)

    # --- Success cases ---

    def test_tc_s53_production_settings_values(self):
        from django.utils.csp import CSP

        loaded = self._production_settings()
        self.assertEqual(loaded["SECURE_HSTS_SECONDS"], 31536000)
        self.assertTrue(loaded["SECURE_HSTS_INCLUDE_SUBDOMAINS"])
        self.assertFalse(loaded.get("SECURE_HSTS_PRELOAD", False))
        self.assertEqual(
            loaded["SECURE_CSP"],
            {
                "script-src": [CSP.SELF, CSP.NONCE],
                "frame-ancestors": [CSP.NONE],
                "form-action": [CSP.SELF],
            },
        )
        self.assertIn("django.middleware.csp.ContentSecurityPolicyMiddleware", loaded["MIDDLEWARE"])

    def test_tc_s53_headers_and_nonce_match_on_pages(self):
        family = Family.objects.create(head_national_id="300000036", mobile_1="0590000036")
        with self._production_overrides():
            beneficiary = Client()
            session = beneficiary.session
            session[SESSION_FAMILY_KEY] = family.id
            session.save()
            staff = self._staff_client()
            pages = [
                (Client(), reverse("login")),
                (beneficiary, reverse("review")),
                (staff, reverse("dashboard_home")),
                (staff, reverse("dashboard_requests")),
                (staff, reverse("dashboard_settings")),
            ]
            for client, url in pages:
                response = client.get(url, secure=True)
                self.assertEqual(response.status_code, 200, url)
                self.assertEqual(
                    response.headers["Strict-Transport-Security"],
                    "max-age=31536000; includeSubDomains",
                )
                csp = response.headers["Content-Security-Policy"]
                self.assertIn("frame-ancestors 'none'", csp)
                self.assertIn("form-action 'self'", csp)
                self.assertNotIn("unsafe-inline", csp)
                content = response.content.decode()
                if "<script" in content:
                    nonce = response.context["csp_nonce"]
                    self.assertIn(f"script-src 'self' 'nonce-{nonce}'", csp)
                    self.assertIn(f'<script nonce="{nonce}">', content)
                    self.assertNotIn("<script>", content)


class DashboardTableSlimmingTests(TestCase):
    """Tests for TASK-39 (amendment 7): drop mobile_2/gender columns and the gender filter."""

    def setUp(self):
        self.client = Client()
        self.staff_user = get_user_model().objects.create_user(
            username="slim_admin",
            password="StrongAdminPassword123!",
            is_staff=True,
        )
        self.gender_male = Gender.objects.get(code="male")
        self.gender_female = Gender.objects.get(code="female")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.male_family = Family.objects.create(
            head_national_id="300003901",
            head_full_name="سليم وهمي",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0590003901",
            mobile_2="0560003901",
            family_size=3,
            housing_status=self.housing_tent,
            spouse_national_id="300003911",
            spouse_full_name="زوجة وهمية",
        )
        self.female_family = Family.objects.create(
            head_national_id="300003902",
            head_full_name="سلمى وهمية",
            head_gender=self.gender_female,
            marital_status=self.marital_married,
            mobile_1="0590003902",
            family_size=2,
            housing_status=self.housing_tent,
            spouse_national_id="300003912",
            spouse_full_name="زوج وهمي",
        )
        self.dashboard_url = reverse("dashboard_home")
        self.client.force_login(self.staff_user)

    # --- Failure cases first ---

    def test_tc_f73_gender_param_is_ignored(self):
        res_all = self.client.get(self.dashboard_url)
        res_gender = self.client.get(f"{self.dashboard_url}?gender={self.gender_female.id}")
        res_live = self.client.get(
            f"{self.dashboard_url}?gender={self.gender_female.id}&partial=1",
            HTTP_X_REQUESTED_WITH="XMLHttpRequest",
        )
        self.assertEqual(res_all.context["total_count"], 2)
        self.assertEqual(res_gender.context["total_count"], 2)
        self.assertEqual(res_live.context["total_count"], 2)
        self.assertNotIn("gender", res_gender.context["filters"])

    def test_tc_f74_invalid_gender_param_returns_200_unchanged(self):
        for value in ("abc", "999999"):
            response = self.client.get(f"{self.dashboard_url}?gender={value}")
            self.assertEqual(response.status_code, 200, value)
            self.assertEqual(response.context["total_count"], 2, value)

    # --- Success cases ---

    def test_tc_s57_table_and_filters_drop_mobile2_and_gender(self):
        response = self.client.get(f"{self.dashboard_url}?partial=1", HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        content = response.content.decode()
        self.assertNotIn("<th>الجوال 2</th>", content)
        self.assertNotIn("<th>الجنس</th>", content)
        self.assertNotIn("0560003901", content)
        self.assertIn("<th>الجوال</th>", content)
        self.assertIn("300003901", content)
        self.assertIn('class="btn btn-secondary btn-sm preview-btn"', content)

        page = self.client.get(self.dashboard_url).content.decode()
        self.assertNotIn('id="filter-gender"', page)
        self.assertIn('id="filter-request-status"', page)
        self.assertIn('id="filter-marital-status"', page)
        self.assertIn('id="filter-housing-status"', page)

        empty = self.client.get(f"{self.dashboard_url}?q=لايوجد").content.decode()
        self.assertIn('colspan="11"', empty)  # 10 after TASK-39, 11 after TASK-40

        combined = self.client.get(
            f"{self.dashboard_url}?q=سلمى&marital_status={self.marital_married.id}"
            f"&housing_status={self.housing_tent.id}"
        )
        self.assertEqual(combined.context["total_count"], 1)
        self.assertContains(combined, "300003902")

    def test_tc_s58_modal_and_form_keep_mobile2_and_gender(self):
        detail = self.client.get(reverse("dashboard_family_detail", args=[self.male_family.id]))
        self.assertEqual(detail.status_code, 200)
        family_json = detail.json()["family"]
        self.assertEqual(family_json["mobile_2"], "0560003901")
        self.assertEqual(family_json["head_gender_name"], self.gender_male.name_ar)

        page = self.client.get(self.dashboard_url)
        self.assertIn(self.gender_female, list(page.context["genders"]))
        content = page.content.decode()
        self.assertIn('id="edit-head-gender"', content)
        self.assertIn('id="edit-mobile-2"', content)

        response = self.client.post(
            reverse("dashboard_family_update", args=[self.male_family.id]),
            {
                "head_national_id": self.male_family.head_national_id,
                "head_full_name": self.male_family.head_full_name,
                "head_gender": str(self.gender_female.id),
                "marital_status": str(self.marital_married.id),
                "mobile_1": self.male_family.mobile_1,
                "mobile_2": "0560003999",
                "family_size": "3",
                "housing_status": str(self.housing_tent.id),
                "spouse_national_id": self.male_family.spouse_national_id,
                "spouse_full_name": self.male_family.spouse_full_name,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.male_family.refresh_from_db()
        self.assertEqual(self.male_family.mobile_2, "0560003999")
        self.assertEqual(self.male_family.head_gender, self.gender_female)


class DashboardLastUpdatedByTests(TestCase):
    """Tests for TASK-40 (amendment 8): show the last account that edited a family."""

    def setUp(self):
        self.client = Client()
        User = get_user_model()
        self.staff_user = User.objects.create_user(
            username="editor_demo",
            password="StrongAdminPassword123!",
            is_staff=True,
        )
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="300004001",
            head_full_name="نادر وهمي",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0590004001",
            family_size=3,
            housing_status=self.housing_tent,
            spouse_national_id="300004011",
            spouse_full_name="هالة وهمية",
        )
        self.dashboard_url = reverse("dashboard_home")
        self.detail_url = reverse("dashboard_family_detail", args=[self.family.id])
        self.client.force_login(self.staff_user)

    def _table_html(self):
        response = self.client.get(
            f"{self.dashboard_url}?partial=1", HTTP_X_REQUESTED_WITH="XMLHttpRequest"
        )
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    # --- Failure cases first ---

    def test_tc_f75_no_editor_shows_dash(self):
        content = self._table_html()
        self.assertIn("<th>المراجع</th>", content)
        self.assertIn('<td class="last-updated-cell">-</td>', content)
        detail = self.client.get(self.detail_url)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["family"]["last_updated_by"], "")

        # Editor account deleted -> SET_NULL -> dash again, no error.
        other = get_user_model().objects.create_user(username="gone_editor", is_staff=True)
        self.family.last_updated_by = other
        self.family.save()
        other.delete()
        content = self._table_html()
        self.assertIn('<td class="last-updated-cell">-</td>', content)
        self.assertEqual(self.client.get(self.detail_url).json()["family"]["last_updated_by"], "")

        page = self.client.get(self.dashboard_url).content.decode()
        self.assertIn('id="modal-last-updated-by"', page)
        self.assertIn('lastUpdatedByEl.textContent = family.last_updated_by || "-";', page)
        self.assertIn('colspan="11"', self.client.get(f"{self.dashboard_url}?q=لايوجد").content.decode())

    def test_tc_f76_username_markup_is_escaped(self):
        tricky = get_user_model().objects.create_user(username='<script>"x"', is_staff=True)
        self.family.last_updated_by = tricky
        self.family.save()
        content = self._table_html()
        self.assertNotIn('<script>"x"', content)
        self.assertIn("&lt;script&gt;&quot;x&quot;", content)
        self.assertEqual(
            self.client.get(self.detail_url).json()["family"]["last_updated_by"], '<script>"x"'
        )

    # --- Success cases ---

    def test_tc_s59_manual_edit_shows_editor(self):
        response = self.client.post(
            reverse("dashboard_family_update", args=[self.family.id]),
            {
                "head_national_id": self.family.head_national_id,
                "head_full_name": "نادر وهمي معدل",
                "head_gender": str(self.gender_male.id),
                "marital_status": str(self.marital_married.id),
                "mobile_1": self.family.mobile_1,
                "mobile_2": "",
                "family_size": "3",
                "housing_status": str(self.housing_tent.id),
                "spouse_national_id": self.family.spouse_national_id,
                "spouse_full_name": self.family.spouse_full_name,
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["family"]["last_updated_by"], "editor_demo")
        self.assertIn('<td class="last-updated-cell">editor_demo</td>', self._table_html())
        self.assertEqual(self.client.get(self.detail_url).json()["family"]["last_updated_by"], "editor_demo")

    def test_tc_s60_approval_shows_reviewer_and_queries_stay_flat(self):
        reviewer = get_user_model().objects.create_user(
            username="reviewer_demo", password="StrongAdminPassword123!", is_staff=True
        )
        update_request = UpdateRequest.objects.create(
            family=self.family,
            status=UpdateRequest.Status.PENDING,
            head_full_name=self.family.head_full_name,
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1=self.family.mobile_1,
            family_size=3,
            housing_status=self.housing_tent,
            spouse_national_id=self.family.spouse_national_id,
            spouse_full_name=self.family.spouse_full_name,
        )
        self.client.force_login(reviewer)
        response = self.client.post(reverse("dashboard_request_approve", args=[update_request.id]))
        self.assertEqual(response.status_code, 200)
        self.assertIn('<td class="last-updated-cell">reviewer_demo</td>', self._table_html())
        self.assertEqual(self.client.get(self.detail_url).json()["family"]["last_updated_by"], "reviewer_demo")

        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as few:
            self._table_html()
        for idx in range(5):
            Family.objects.create(
                head_national_id=f"30000410{idx}",
                mobile_1=f"059000410{idx}",
                last_updated_by=self.staff_user if idx % 2 else reviewer,
            )
        with CaptureQueriesContext(connection) as many:
            content = self._table_html()
        self.assertIn('<td class="last-updated-cell">editor_demo</td>', content)
        self.assertEqual(len(few.captured_queries), len(many.captured_queries))
