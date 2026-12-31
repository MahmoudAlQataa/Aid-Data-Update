"""TASK-46 (amendment 9.6): children counts in the admin add/edit family form.

Fake data only. Failure cases first (TC-F84), then success cases (TC-S68).
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Family, Gender, HousingStatus, MaritalStatus

LIMIT_2_MESSAGE = (
    "مجموع عدد الأبناء الذكور والإناث يجب ألا يتجاوز 2 "
    "(عدد الأفراد دون رب الأسرة والزوج/ة)."
)


class AdminFamilyChildrenCountTests(TestCase):
    def setUp(self):
        self.staff_user = get_user_model().objects.create_user(
            username="task46_staff",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.marital_single = MaritalStatus.objects.get(code="single")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="946000001",
            head_full_name="أسرة وهمية للمهمة 46",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0594600001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="966000001",
            spouse_full_name="زوجة وهمية",
            male_children_count=1,
            female_children_count=1,
        )
        self.create_url = reverse("dashboard_family_create")
        self.update_url = reverse("dashboard_family_update", args=[self.family.id])
        self.detail_url = reverse("dashboard_family_detail", args=[self.family.id])
        self.client.force_login(self.staff_user)

    def _payload(self, head_national_id="946000002", **overrides):
        data = {
            "head_national_id": head_national_id,
            "head_full_name": "اسم وهمي جديد",
            "head_gender": str(self.gender_male.id),
            "marital_status": str(self.marital_married.id),
            "mobile_1": "0594600002",
            "mobile_2": "",
            "family_size": "4",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "966000002",
            "spouse_full_name": "زوجة وهمية جديدة",
            "male_children_count": "",
            "female_children_count": "",
        }
        data.update(overrides)
        return data

    def _update_payload(self, **overrides):
        return self._payload(
            head_national_id=self.family.head_national_id,
            mobile_1=self.family.mobile_1,
            spouse_national_id=self.family.spouse_national_id,
            **overrides,
        )

    # --- Failure cases first (TC-F84) ---

    def test_tc_f84_update_married_four_with_three_children_rejected(self):
        res = self.client.post(
            self.update_url,
            self._update_payload(male_children_count="2", female_children_count="1"),
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn(LIMIT_2_MESSAGE, res.json()["errors"])
        self.family.refresh_from_db()
        self.assertEqual(self.family.male_children_count, 1)
        self.assertEqual(self.family.female_children_count, 1)

    def test_tc_f84_create_married_four_with_three_children_rejected(self):
        res = self.client.post(
            self.create_url,
            self._payload(male_children_count="3", female_children_count="0"),
        )
        self.assertEqual(res.status_code, 400)
        self.assertIn(LIMIT_2_MESSAGE, res.json()["errors"])
        self.assertFalse(Family.objects.filter(head_national_id="946000002").exists())

    def test_tc_f84_negative_or_non_numeric_rejected_on_create_and_update(self):
        cases = [
            ("male_children_count", "-1", "عدد الأبناء الذكور يجب أن يكون صفراً أو أكثر."),
            ("female_children_count", "-2", "عدد الأبناء الإناث يجب أن يكون صفراً أو أكثر."),
            ("male_children_count", "abc", "عدد الأبناء الذكور يجب أن يكون رقماً صحيحاً."),
            ("female_children_count", "1.5", "عدد الأبناء الإناث يجب أن يكون رقماً صحيحاً."),
        ]
        for field, value, message in cases:
            with self.subTest(endpoint="create", field=field, value=value):
                res = self.client.post(self.create_url, self._payload(**{field: value}))
                self.assertEqual(res.status_code, 400)
                self.assertIn(message, res.json()["errors"])
            with self.subTest(endpoint="update", field=field, value=value):
                res = self.client.post(self.update_url, self._update_payload(**{field: value}))
                self.assertEqual(res.status_code, 400)
                self.assertIn(message, res.json()["errors"])
        self.assertFalse(Family.objects.filter(head_national_id="946000002").exists())
        self.family.refresh_from_db()
        self.assertEqual(self.family.male_children_count, 1)
        self.assertEqual(self.family.female_children_count, 1)

    # --- Success cases (TC-S68) ---

    def test_tc_s68_create_saves_children_counts(self):
        res = self.client.post(
            self.create_url,
            self._payload(male_children_count="1", female_children_count="1"),
        )
        self.assertEqual(res.status_code, 201)
        body = res.json()["family"]
        self.assertEqual(body["male_children_count"], 1)
        self.assertEqual(body["female_children_count"], 1)
        created = Family.objects.get(head_national_id="946000002")
        self.assertEqual(created.male_children_count, 1)
        self.assertEqual(created.female_children_count, 1)

    def test_tc_s68_update_saves_children_counts_and_detail_returns_them(self):
        res = self.client.post(
            self.update_url,
            self._update_payload(male_children_count="0", female_children_count="2"),
        )
        self.assertEqual(res.status_code, 200)
        self.family.refresh_from_db()
        self.assertEqual(self.family.male_children_count, 0)
        self.assertEqual(self.family.female_children_count, 2)

        detail = self.client.get(self.detail_url).json()["family"]
        self.assertEqual(detail["male_children_count"], 0)
        self.assertEqual(detail["female_children_count"], 2)

    def test_tc_s68_both_blank_accepted_on_create_and_update(self):
        res_create = self.client.post(self.create_url, self._payload())
        self.assertEqual(res_create.status_code, 201)
        created = Family.objects.get(head_national_id="946000002")
        self.assertIsNone(created.male_children_count)
        self.assertIsNone(created.female_children_count)

        res_update = self.client.post(self.update_url, self._update_payload())
        self.assertEqual(res_update.status_code, 200)
        self.family.refresh_from_db()
        self.assertIsNone(self.family.male_children_count)
        self.assertIsNone(self.family.female_children_count)

    def test_tc_s68_limit_skipped_when_a_value_is_missing(self):
        # One count blank: no limit check, the filled count is saved.
        res = self.client.post(
            self.update_url,
            self._update_payload(male_children_count="5", female_children_count=""),
        )
        self.assertEqual(res.status_code, 200)
        self.family.refresh_from_db()
        self.assertEqual(self.family.male_children_count, 5)
        self.assertIsNone(self.family.female_children_count)

        # family_size blank: no limit check either.
        res = self.client.post(
            self.update_url,
            self._update_payload(
                family_size="", male_children_count="4", female_children_count="4"
            ),
        )
        self.assertEqual(res.status_code, 200)

    def test_tc_s68_not_married_limit_excludes_head_only(self):
        res = self.client.post(
            self.create_url,
            self._payload(
                marital_status=str(self.marital_single.id),
                spouse_national_id="",
                spouse_full_name="",
                male_children_count="2",
                female_children_count="1",
            ),
        )
        self.assertEqual(res.status_code, 201)

    def test_tc_s68_edit_form_has_children_fields_filled_from_details(self):
        res = self.client.get(reverse("dashboard_home"))
        self.assertEqual(res.status_code, 200)
        html = res.content.decode()
        self.assertIn('name="male_children_count"', html)
        self.assertIn('name="female_children_count"', html)
        self.assertIn(
            'getElementById("edit-male-children-count").value = '
            'family.male_children_count ?? ""',
            html,
        )
        self.assertIn(
            'getElementById("edit-female-children-count").value = '
            'family.female_children_count ?? ""',
            html,
        )
        # The preview modal lists both counts.
        self.assertIn('["عدد الأبناء الذكور", family.male_children_count]', html)
        self.assertIn('["عدد الأبناء الإناث", family.female_children_count]', html)
