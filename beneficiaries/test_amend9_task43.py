"""TASK-43 (amendment 9.3): a widowed head's spouse cannot be injured or a special case.

Fake data only. Failure cases first (TC-F80, TC-F81) for /review/ and the admin
family save endpoints, then success cases (TC-S63, TC-S64, TC-S65 server part).
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import (
    Family,
    Gender,
    HousingStatus,
    InjuryType,
    MaritalStatus,
    SpecialCaseType,
    UpdateRequest,
)
from .views import SESSION_FAMILY_KEY

REVIEW_MESSAGE = (
    "الحالة الاجتماعية أرمل/ة تعني أن الزوج/الزوجة متوفى، "
    "فألغِ اختيار جريح وحالة خاصة. اترك شهيد مختاراً، "
    "أو ألغِه إذا كانت الوفاة طبيعية."
)
ADMIN_MESSAGE = (
    "الزوج/الزوجة: لا يمكن اختيار جريح أو حالة خاصة عندما تكون الحالة "
    "الاجتماعية أرمل/ة."
)


class _Task43Data:
    def make_lookups(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital = {
            code: MaritalStatus.objects.get(code=code)
            for code in ("married", "single", "widowed", "divorced")
        }
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.injury_type = InjuryType.objects.filter(is_active=True).first()
        self.special_type = SpecialCaseType.objects.filter(is_active=True).first()

    def spouse_case_fields(self, case):
        if case == "injured":
            return {
                "spouse_is_injured": "on",
                "spouse_injury_date": "2024-01-10",
                "spouse_injury_type": str(self.injury_type.id),
            }
        if case == "special":
            return {
                "spouse_is_special_case": "on",
                "spouse_special_case_type": str(self.special_type.id),
            }
        if case == "martyr":
            return {"spouse_is_martyr": "on", "spouse_martyrdom_date": "2024-01-10"}
        return {}


class ReviewWidowedSpouseTests(_Task43Data, TestCase):
    def setUp(self):
        self.make_lookups()
        self.family = Family.objects.create(
            head_national_id="143000001",
            head_full_name="اسم وهمي للمهمة 43",
            head_gender=self.gender_male,
            marital_status=self.marital["widowed"],
            mobile_1="0591430001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="243000001",
            spouse_full_name="زوج/ة وهمي/ة",
        )
        self.review_url = reverse("review")
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def _payload(self, marital_code, *cases):
        data = {
            "head_full_name": "اسم وهمي للمهمة 43",
            "head_gender": str(self.gender_male.id),
            "head_birth_date": "1980-01-01",
            "marital_status": str(self.marital[marital_code].id),
            "mobile_1": "0591430001",
            "mobile_2": "",
            "family_size": "4",
            "male_children_count": "1",
            "female_children_count": "1",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "243000001",
            "spouse_full_name": "زوج/ة وهمي/ة",
            "member_count": "0",
        }
        for case in cases:
            data.update(self.spouse_case_fields(case))
        return data

    def _assert_rejected(self, response):
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, REVIEW_MESSAGE)
        self.assertEqual(response.context["field_errors"]["spouse_cases"], [REVIEW_MESSAGE])
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    # ---------- Failure cases ----------

    def test_tc_f80_widowed_with_injured_spouse_rejected(self):
        self._assert_rejected(
            self.client.post(self.review_url, self._payload("widowed", "injured"))
        )

    def test_tc_f80_widowed_injured_without_injury_fields_only_one_spouse_error(self):
        data = self._payload("widowed")
        data["spouse_is_injured"] = "on"
        response = self.client.post(self.review_url, data)
        self._assert_rejected(response)
        field_errors = response.context["field_errors"]
        self.assertNotIn("spouse_injury_date", field_errors)
        self.assertNotIn("spouse_injury_type", field_errors)

    def test_tc_f81_widowed_with_special_case_spouse_rejected(self):
        self._assert_rejected(
            self.client.post(self.review_url, self._payload("widowed", "special"))
        )

    def test_tc_f80_widowed_martyr_plus_injured_shows_widowed_message_once(self):
        response = self.client.post(
            self.review_url, self._payload("widowed", "martyr", "injured")
        )
        self._assert_rejected(response)

    # ---------- Success cases ----------

    def test_tc_s63_widowed_without_martyr_or_other_case_accepted(self):
        response = self.client.post(self.review_url, self._payload("widowed"))
        self.assertEqual(response.status_code, 302)
        request = UpdateRequest.objects.get(family=self.family)
        self.assertFalse(request.spouse_is_martyr)
        self.assertFalse(request.spouse_is_injured)
        self.assertFalse(request.spouse_is_special_case)

    def test_tc_s63_widowed_with_martyr_accepted(self):
        response = self.client.post(self.review_url, self._payload("widowed", "martyr"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(UpdateRequest.objects.get(family=self.family).spouse_is_martyr)

    def test_tc_s64_married_with_martyr_spouse_accepted(self):
        response = self.client.post(self.review_url, self._payload("married", "martyr"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(UpdateRequest.objects.get(family=self.family).spouse_is_martyr)

    def test_tc_s64_married_with_injured_spouse_still_accepted(self):
        response = self.client.post(self.review_url, self._payload("married", "injured"))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(UpdateRequest.objects.get(family=self.family).spouse_is_injured)

    def test_tc_s65_review_page_has_widowed_hook_for_saved_injured_spouse(self):
        self.family.spouse_is_injured = True
        self.family.spouse_injury_type = self.injury_type
        self.family.save()
        html = self.client.get(self.review_url).content.decode()
        self.assertIn('id="spouse_injured_option"', html)
        self.assertIn('id="spouse_special_option"', html)
        self.assertIn("function syncSpouseCasesForWidowed(code)", html)
        # Runs on page load too (syncMaritalStatus(false) calls it).
        self.assertIn("syncSpouseCasesForWidowed(code);", html)
        self.assertIn("syncMaritalStatus(false);", html)


class AdminWidowedSpouseTests(_Task43Data, TestCase):
    def setUp(self):
        self.make_lookups()
        self.staff_user = get_user_model().objects.create_user(
            username="task43_staff", password="FakePass-43-x", is_staff=True
        )
        self.client.force_login(self.staff_user)
        self.family = Family.objects.create(
            head_national_id="143000002",
            head_full_name="أسرة وهمية للأدمن 43",
            marital_status=self.marital["married"],
            mobile_1="0591430002",
        )

    def _payload(self, national_id, marital_code, *cases):
        data = {
            "head_national_id": national_id,
            "mobile_1": "0591430002",
            "marital_status": str(self.marital[marital_code].id),
        }
        for case in cases:
            data.update(self.spouse_case_fields(case))
        return data

    def _create(self, *args):
        return self.client.post(
            reverse("dashboard_family_create"), self._payload("143000099", *args)
        )

    def _update(self, *args):
        return self.client.post(
            reverse("dashboard_family_update", args=[self.family.id]),
            self._payload("143000002", *args),
        )

    # ---------- Failure cases ----------

    def test_tc_f80_admin_widowed_with_injured_spouse_rejected(self):
        for save in (self._create, self._update):
            with self.subTest(save=save.__name__):
                response = save("widowed", "injured")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json(), {"ok": False, "errors": [ADMIN_MESSAGE]})
        self.assertFalse(Family.objects.filter(head_national_id="143000099").exists())
        self.family.refresh_from_db()
        self.assertEqual(self.family.marital_status, self.marital["married"])

    def test_tc_f81_admin_widowed_with_special_case_spouse_rejected(self):
        for save in (self._create, self._update):
            with self.subTest(save=save.__name__):
                response = save("widowed", "special")
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json(), {"ok": False, "errors": [ADMIN_MESSAGE]})
        self.assertFalse(Family.objects.filter(head_national_id="143000099").exists())

    # ---------- Success cases ----------

    def test_tc_s63_admin_widowed_without_spouse_case_accepted(self):
        response = self._update("widowed")
        self.assertEqual(response.status_code, 200)
        self.family.refresh_from_db()
        self.assertEqual(self.family.marital_status, self.marital["widowed"])
        self.assertFalse(self.family.spouse_is_martyr)

    def test_tc_s64_admin_married_with_martyr_spouse_accepted(self):
        response = self._create("married", "martyr")
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Family.objects.get(head_national_id="143000099").spouse_is_martyr)

    def test_tc_s65_dashboard_has_widowed_hook(self):
        html = self.client.get(reverse("dashboard_home")).content.decode()
        self.assertIn('id="edit-spouse-injured-option"', html)
        self.assertIn('id="edit-spouse-special-option"', html)
        self.assertIn("function syncSpouseCasesForWidowed(maritalCode)", html)
        self.assertIn("syncSpouseCasesForWidowed(maritalCode);", html)
