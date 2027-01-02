"""TASK-42 (amendment 9.2): children count excludes the head (and the spouse if married).

Fake data only. Failure cases first (TC-F78, TC-F79), then success cases (TC-S62).
"""

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .models import Family, Gender, HousingStatus, MaritalStatus, UpdateRequest
from .services import FormErrors, add_children_limit_error, max_children_allowed
from .views import SESSION_FAMILY_KEY

HINT = "الأبناء فقط، بدون رب الأسرة والزوج/ة."
MARRIED_7_MESSAGE = (
    "عدد الأبناء لا يشمل الأب والأم. "
    "إذا كان عدد الأفراد 7 والحالة الاجتماعية متزوج/ة، فأكبر عدد للأبناء 5."
)
NOT_MARRIED_4_MESSAGE = (
    "عدد الأبناء لا يشمل رب الأسرة. إذا كان عدد الأفراد 4، فأكبر عدد للأبناء 3."
)


class MaxChildrenAllowedTests(SimpleTestCase):
    def test_married_excludes_head_and_spouse(self):
        self.assertEqual(max_children_allowed(7, "married"), 5)

    def test_other_statuses_exclude_head_only(self):
        for code in ("single", "widowed", "divorced"):
            with self.subTest(code=code):
                self.assertEqual(max_children_allowed(4, code), 3)

    def test_limit_never_below_zero(self):
        self.assertEqual(max_children_allowed(1, "married"), 0)
        self.assertEqual(max_children_allowed(1, "single"), 0)

    def test_admin_mode_error_uses_admin_message(self):
        errors = FormErrors()
        self.assertTrue(add_children_limit_error(errors, 6, 7, "married"))
        self.assertEqual(errors.fields["children_total"], list(errors))
        self.assertIn("5", errors[0])
        self.assertNotIn("وأنت متزوج", errors[0])
        self.assertFalse(add_children_limit_error(FormErrors(), 5, 7, "married"))


class ReviewChildrenLimitTests(TestCase):
    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital = {
            code: MaritalStatus.objects.get(code=code)
            for code in ("married", "single", "widowed", "divorced")
        }
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="142000001",
            head_full_name="اسم وهمي للمهمة 42",
            head_gender=self.gender_male,
            marital_status=self.marital["married"],
            mobile_1="0591420001",
            family_size=7,
            housing_status=self.housing_tent,
            spouse_national_id="242000001",
            spouse_full_name="زوجة وهمية",
        )
        self.review_url = reverse("review")
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def _payload(self, marital_code, family_size, male, female):
        return {
            "head_full_name": "اسم وهمي للمهمة 42",
            "head_gender": str(self.gender_male.id),
            "head_birth_date": "1980-01-01",
            "marital_status": str(self.marital[marital_code].id),
            "mobile_1": "0591420001",
            "mobile_2": "",
            "family_size": str(family_size),
            "male_children_count": str(male),
            "female_children_count": str(female),
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "242000001",
            "spouse_full_name": "زوجة وهمية",
            "member_count": "0",
        }

    # ---------- Failure cases ----------

    def test_tc_f78_married_seven_with_six_children_rejected(self):
        response = self.client.post(self.review_url, self._payload("married", 7, 4, 2))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, MARRIED_7_MESSAGE)
        self.assertEqual(
            response.context["field_errors"]["children_total"], [MARRIED_7_MESSAGE]
        )
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    def test_tc_f79_not_married_four_with_four_children_rejected(self):
        for code in ("single", "divorced", "widowed"):
            with self.subTest(code=code):
                response = self.client.post(self.review_url, self._payload(code, 4, 4, 0))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, NOT_MARRIED_4_MESSAGE)
                self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    # ---------- Success cases ----------

    def test_tc_s62_married_seven_with_five_children_accepted(self):
        response = self.client.post(self.review_url, self._payload("married", 7, 3, 2))
        self.assertEqual(response.status_code, 302)
        request = UpdateRequest.objects.get(family=self.family)
        self.assertEqual(request.male_children_count + request.female_children_count, 5)

    def test_tc_s62_widowed_four_with_three_children_accepted(self):
        response = self.client.post(self.review_url, self._payload("widowed", 4, 1, 2))
        self.assertEqual(response.status_code, 302)
        self.assertTrue(UpdateRequest.objects.filter(family=self.family).exists())

    def test_tc_s62_hint_shown_under_both_children_fields(self):
        html = self.client.get(self.review_url).content.decode()
        self.assertEqual(html.count(HINT), 2)
        for field in ("male_children_count", "female_children_count"):
            block = html.split(f'name="{field}"', 1)[1].split("</div>", 1)[0]
            self.assertIn(HINT, block)
