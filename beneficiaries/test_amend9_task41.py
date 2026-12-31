"""TASK-41 (amendment 9.1): field-linked error messages on /review/.

Fake data only. Failure cases first (TC-F77), then success cases (TC-S61).
"""

import re

from django.contrib.auth import get_user_model
from django.http import QueryDict
from django.test import TestCase
from django.urls import reverse

from .models import Family, Gender, HousingStatus, MaritalStatus, UpdateRequest
from .services import FormErrors, parse_and_validate_review_submission
from .views import SESSION_FAMILY_KEY


class ReviewFieldErrorsTests(TestCase):
    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.gender_female = Gender.objects.get(code="female")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="141000001",
            head_full_name="اسم وهمي أول للاختبار",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591410001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="241000001",
            spouse_full_name="زوجة وهمية",
        )
        self.review_url = reverse("review")
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def _payload(self, **overrides):
        data = {
            "head_full_name": "اسم وهمي أول للاختبار",
            "head_gender": str(self.gender_male.id),
            "head_birth_date": "1980-01-01",
            "marital_status": str(self.marital_married.id),
            "mobile_1": "0591410001",
            "mobile_2": "",
            "family_size": "4",
            "male_children_count": "1",
            "female_children_count": "1",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "241000001",
            "spouse_full_name": "زوجة وهمية",
            "member_count": "0",
        }
        data.update(overrides)
        return data

    def _member(self, index=0, **overrides):
        prefix = f"member_{index}_"
        data = {
            f"{prefix}full_name": "فرد وهمي",
            f"{prefix}national_id": f"34100000{index + 1}",
            f"{prefix}gender": str(self.gender_female.id),
            f"{prefix}is_child": "on",
            f"{prefix}birth_date": "2017-04-12",
        }
        data.update({f"{prefix}{key}": value for key, value in overrides.items()})
        return data

    def _assert_error_under(self, html, field_name, message):
        pattern = (
            r'name="' + re.escape(field_name) + r'"[^>]*>\s*'
            r'<p class="field-error">' + re.escape(message) + r"</p>"
        )
        self.assertRegex(html, pattern)

    # ---------- Failure cases (TC-F77) ----------

    def test_tc_f77_empty_and_invalid_fields_show_errors_under_each_field(self):
        response = self.client.post(
            self.review_url,
            self._payload(head_full_name="", mobile_1="0612345678", family_size="5"),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())
        html = response.content.decode()

        name_msg = "اكتب اسم رب الأسرة رباعياً (الاسم واسم الأب والجد والعائلة)."
        mobile_msg = "اكتب رقم الجوال 1 صحيحاً: 10 أرقام إنجليزية يبدأ بـ 05، دون مسافات أو رموز."
        self.assertEqual(response.context["field_errors"]["head_full_name"], [name_msg])
        self.assertEqual(response.context["field_errors"]["mobile_1"], [mobile_msg])
        self._assert_error_under(html, "head_full_name", name_msg)
        self._assert_error_under(html, "mobile_1", mobile_msg)

        # Short summary with the error count at the top, no repeated field messages.
        self.assertContains(response, 'id="error-summary"')
        self.assertContains(response, "عدد الأخطاء: 2.")
        summary = html.split('id="error-summary"', 1)[1].split("</div>", 1)[0]
        self.assertNotIn(mobile_msg, summary)

        # Entered values stay.
        self.assertContains(response, 'value="0612345678"')
        self.assertContains(response, 'name="family_size" value="5"')

    def test_tc_f77_member_card_error_shows_inside_that_card(self):
        payload = self._payload(member_count="2")
        payload.update(self._member(0))
        payload.update(self._member(1, national_id="123", full_name=""))
        response = self.client.post(self.review_url, payload)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

        members = response.context["members"]
        self.assertEqual(members[0].field_errors, {})
        self.assertEqual(
            members[1].field_errors,
            {
                "full_name": ["اكتب اسم الفرد."],
                "national_id": [
                    "اكتب رقم هوية الفرد صحيحاً: 9 أرقام إنجليزية، دون مسافات أو حروف."
                ],
            },
        )
        html = response.content.decode()
        self._assert_error_under(html, "member_1_full_name", "اكتب اسم الفرد.")
        self._assert_error_under(
            html,
            "member_1_national_id",
            "اكتب رقم هوية الفرد صحيحاً: 9 أرقام إنجليزية، دون مسافات أو حروف.",
        )
        self.assertNotRegex(html, r'name="member_0_national_id"[^>]*>\s*<p class="field-error">')
        self.assertEqual(html.count('class="member-card has-errors"'), 1)
        self.assertContains(response, "عدد الأخطاء: 2.")
        self.assertContains(response, 'value="123"')

    def test_tc_f77_member_without_status_shows_error_in_card(self):
        payload = self._payload(member_count="1")
        payload.update(self._member(0, is_child=""))
        payload.pop("member_0_is_child")
        response = self.client.post(self.review_url, payload)
        self.assertEqual(response.status_code, 200)
        status_errors = response.context["members"][0].field_errors["statuses"]
        self.assertEqual(len(status_errors), 1)
        self.assertIn("اختر حالة واحدة على الأقل لهذا الفرد", status_errors[0])
        self.assertContains(response, 'class="member-card has-errors"')

    def test_tc_f77_service_returns_flat_list_and_field_links(self):
        payload = QueryDict(mutable=True)
        payload.update(self._payload(head_gender="", member_count="1"))
        payload.update(self._member(0, gender=""))
        _, errors, form_state = parse_and_validate_review_submission(payload, self.family)

        self.assertIsInstance(errors, FormErrors)
        self.assertTrue(errors.beneficiary)
        self.assertEqual(errors.fields, {"head_gender": ["اختر الجنس من القائمة."]})
        self.assertEqual(errors.members, {0: {"gender": ["اختر جنس الفرد من القائمة."]}})
        self.assertEqual(errors.general, [])
        self.assertEqual(
            list(errors),
            ["اختر الجنس من القائمة.", "الفرد #1: اختر جنس الفرد من القائمة."],
        )
        self.assertEqual(
            form_state["members"][0].field_errors,
            {"gender": ["اختر جنس الفرد من القائمة."]},
        )

    def test_tc_f77_general_error_is_listed_in_summary(self):
        response = self.client.post(self.review_url, self._payload(member_count="abc"))
        self.assertEqual(response.status_code, 200)
        message = "حدث خطأ في بطاقات الأفراد. حدّث الصفحة ثم أضف الأفراد من جديد."
        self.assertEqual(response.context["general_errors"], [message])
        summary = response.content.decode().split('id="error-summary"', 1)[1]
        self.assertIn(message, summary.split("</div>", 1)[0])
        self.assertContains(response, "عدد الأخطاء: 1.")

    def test_tc_f77_page_scrolls_to_first_error(self):
        response = self.client.post(self.review_url, self._payload(mobile_1=""))
        self.assertContains(response, 'querySelectorAll("#review-form .field-error")')
        self.assertContains(response, "scrollIntoView")

    def test_approved_request_post_shows_summary_message(self):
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
        response = self.client.post(self.review_url, self._payload())
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "لا يمكن تعديل الطلب بعد قبوله واعتماده.", status_code=403)
        self.assertContains(response, "عدد الأخطاء: 1.", status_code=403)

    # ---------- Success cases (TC-S61) ----------

    def test_tc_s61_valid_submission_saves_without_error_messages(self):
        payload = self._payload(member_count="1")
        payload.update(self._member(0))
        response = self.client.post(self.review_url, payload)
        self.assertRedirects(response, self.review_url)
        self.assertEqual(
            UpdateRequest.objects.get(family=self.family).status,
            UpdateRequest.Status.PENDING,
        )
        page = self.client.get(self.review_url)
        self.assertNotContains(page, 'id="error-summary"')
        self.assertNotContains(page, '<p class="field-error">')

    def test_tc_s61_get_page_has_no_error_markup(self):
        response = self.client.get(self.review_url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["field_errors"], {})
        self.assertNotContains(response, 'id="error-summary"')
        self.assertNotContains(response, 'class="member-card has-errors"')


class AdminErrorsFormatTests(TestCase):
    """TC-S61: dashboard JSON errors keep their format and wording."""

    def setUp(self):
        self.staff_user = get_user_model().objects.create_user(
            username="task41_staff", password="FakePass-41-x", is_staff=True
        )
        self.client.force_login(self.staff_user)

    def test_tc_s61_admin_create_errors_keep_json_format_and_text(self):
        response = self.client.post(
            reverse("dashboard_family_create"),
            {"head_national_id": "", "mobile_1": "0612345678", "head_gender": "abc"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            response.json(),
            {
                "ok": False,
                "errors": [
                    "حقل رقم هوية رب الأسرة إجباري.",
                    "قيمة الجنس غير صالحة.",
                    "رقم الجوال 1: رقم الجوال يجب أن يتكون من 10 أرقام ويبدأ بـ 05.",
                ],
            },
        )

    def test_tc_s61_admin_valid_create_still_succeeds(self):
        response = self.client.post(
            reverse("dashboard_family_create"),
            {"head_national_id": "141000099", "mobile_1": "0591410099"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(response.json()["ok"])
        self.assertTrue(Family.objects.filter(head_national_id="141000099").exists())
