"""TASK-45 (amendment 9.5): children confirmation before submitting /review/.

The dialog runs in the browser only, so these tests check the server-rendered
markup and script; TC-F83 and TC-S67 are verified manually in the browser.
Fake data only.
"""

from django.test import TestCase
from django.urls import reverse

from .models import Family, Gender, HousingStatus, MaritalStatus, UpdateRequest
from .views import SESSION_FAMILY_KEY

MSG_NONE = (
    "لم تُضف أي طفل. إذا كان عندك أطفال عمرهم 15 سنة أو أقل "
    "فيجب إضافتهم في قسم أفراد الأسرة."
)
MSG_SOME = "أضفت X أطفال. تأكد أنك أضفت كل طفل عمره 15 سنة أو أقل."


class ChildrenConfirmTests(TestCase):
    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="145000001",
            head_full_name="اسم وهمي للمهمة 45",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591450001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="245000001",
            spouse_full_name="زوجة وهمية",
        )
        self.review_url = reverse("review")
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def _payload(self):
        return {
            "head_full_name": "اسم وهمي للمهمة 45",
            "head_gender": str(self.gender_male.id),
            "head_birth_date": "1980-01-01",
            "marital_status": str(self.marital_married.id),
            "mobile_1": "0591450001",
            "mobile_2": "",
            "family_size": "4",
            "male_children_count": "1",
            "female_children_count": "1",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "245000001",
            "spouse_full_name": "زوجة وهمية",
            "member_count": "0",
        }

    # ---------- Failure-side cases (TC-F83: "back" must not submit) ----------

    def test_tc_f83_dialog_has_back_button_and_blocks_submit(self):
        response = self.client.get(self.review_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="children-confirm-back"')
        self.assertContains(response, "رجوع للتعديل")
        html = response.content.decode()
        self.assertIn("event.preventDefault();", html)
        self.assertIn('form.addEventListener("submit"', html)

    def test_tc_f83_dialog_hidden_by_default(self):
        response = self.client.get(self.review_url)
        self.assertContains(
            response, 'class="confirm-overlay hidden" id="children-confirm"'
        )

    def test_tc_f83_no_dialog_when_request_is_approved(self):
        response = self.client.post(self.review_url, self._payload())
        self.assertRedirects(response, self.review_url)
        UpdateRequest.objects.filter(family=self.family).update(
            status=UpdateRequest.Status.APPROVED
        )
        response = self.client.get(self.review_url)
        self.assertNotContains(response, 'id="children-confirm"')
        self.assertNotContains(response, MSG_NONE)

    # ---------- Success cases (TC-S67) ----------

    def test_tc_s67_both_messages_rendered(self):
        response = self.client.get(self.review_url)
        self.assertContains(response, f'data-msg-none="{MSG_NONE}"')
        self.assertContains(response, f'data-msg-some="{MSG_SOME}"')

    def test_tc_s67_dialog_markup_and_continue_button(self):
        response = self.client.get(self.review_url)
        self.assertContains(response, 'role="dialog"')
        self.assertContains(response, 'aria-modal="true"')
        self.assertContains(response, 'aria-labelledby="children-confirm-title"')
        self.assertContains(response, 'id="children-confirm-continue"')
        self.assertContains(response, "متابعة الإرسال")

    def test_tc_s67_counts_children_fields_and_child_cards(self):
        html = self.client.get(self.review_url).content.decode()
        self.assertIn('readCount("male_children_count")', html)
        self.assertIn('readCount("female_children_count")', html)
        self.assertIn(
            "#members-container [data-member-card] "
            'input[data-name="is_child"]:checked',
            html,
        )

    def test_tc_s67_server_submission_is_unchanged(self):
        response = self.client.post(self.review_url, self._payload())
        self.assertRedirects(response, self.review_url)
        self.assertEqual(
            UpdateRequest.objects.get(family=self.family).status,
            UpdateRequest.Status.PENDING,
        )
