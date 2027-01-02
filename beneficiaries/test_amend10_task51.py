"""TASK-51 (amendment 10.3): beneficiary-facing texts on /review/.

Fake data only. Failure cases first (TC-F92), then success cases (TC-S74).
"""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import (
    Family,
    FamilyMember,
    Gender,
    HousingStatus,
    MaritalStatus,
    UpdateRequest,
)
from .services import (
    FormErrors,
    add_children_limit_error,
    approve_update_request,
    reopen_update_request,
)
from .views import SESSION_FAMILY_KEY

MARRIED_7_MESSAGE = (
    "عدد الأبناء لا يشمل الأب والأم. "
    "إذا كان عدد الأفراد 7 والحالة الاجتماعية متزوج/ة، فأكبر عدد للأبناء 5."
)
CHILD_LABEL = "طفل (15 سنة أو أقل)"
OLD_CHILD_LABEL = "طفل (≤ 15 سنة)"
NEEDS_EDIT_BANNER = (
    "طلبك يحتاج إلى تعديل — يرجى مراجعة الملاحظة وتعديل البيانات ثم إعادة الإرسال"
)
OLD_REJECTED_BANNER = "تم رفض الطلب"


class Amend10Task51Tests(TestCase):
    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.reviewer = get_user_model().objects.create_user(
            username="task51_reviewer", password="StrongPassword123!", is_staff=True
        )
        self.family = Family.objects.create(
            head_national_id="951000001",
            head_full_name="أسرة وهمية للمهمة 51",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0595100001",
            family_size=7,
            housing_status=self.housing_tent,
            spouse_national_id="951000002",
            spouse_full_name="زوجة وهمية",
        )
        FamilyMember.objects.create(
            family=self.family,
            national_id="951000003",
            full_name="طفل وهمي",
            is_child=True,
            birth_date=date(2020, 5, 1),
        )
        self.review_url = reverse("review")
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def _payload(self, male, female):
        return {
            "head_full_name": "أسرة وهمية للمهمة 51",
            "head_gender": str(self.gender_male.id),
            "head_birth_date": "1980-01-01",
            "marital_status": str(self.marital_married.id),
            "mobile_1": "0595100001",
            "mobile_2": "",
            "family_size": "7",
            "male_children_count": str(male),
            "female_children_count": str(female),
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "951000002",
            "spouse_full_name": "زوجة وهمية",
            "member_count": "0",
        }

    def _create_request(self, status):
        return UpdateRequest.objects.create(
            family=self.family,
            head_full_name="أسرة وهمية للمهمة 51",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0595100001",
            family_size=7,
            male_children_count=2,
            female_children_count=1,
            housing_status=self.housing_tent,
            spouse_national_id="951000002",
            spouse_full_name="زوجة وهمية",
            status=status,
        )

    # ---------- Failure cases ----------

    def test_tc_f92_married_limit_message_is_neutral(self):
        errors = FormErrors()
        self.assertTrue(add_children_limit_error(errors, 6, 7, "married"))
        response = self.client.post(self.review_url, self._payload(4, 2))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, MARRIED_7_MESSAGE)
        self.assertNotContains(response, "وأنت متزوج")
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())

    # ---------- Success cases ----------

    def test_tc_s74_child_label_without_symbol_in_card_and_template(self):
        html = self.client.get(self.review_url).content.decode()
        self.assertNotIn("≤", html)
        self.assertNotIn(OLD_CHILD_LABEL, html)
        # One in the existing member card, one in the new-card template.
        self.assertEqual(html.count(CHILD_LABEL), 2)
        template_block = html.split("<template", 1)[1]
        self.assertIn(CHILD_LABEL, template_block)

    def test_tc_s74_rejected_request_shows_needs_edit_banner(self):
        update_request = self._create_request(UpdateRequest.Status.REJECTED)
        update_request.rejection_note = "ملاحظة وهمية"
        update_request.save()
        response = self.client.get(self.review_url)
        self.assertContains(response, NEEDS_EDIT_BANNER)
        self.assertContains(response, "ملاحظة وهمية")
        self.assertNotContains(response, OLD_REJECTED_BANNER)

    def test_tc_s74_reopened_approved_request_shows_needs_edit_banner(self):
        update_request = self._create_request(UpdateRequest.Status.PENDING)
        approve_update_request(update_request, self.reviewer)
        update_request.refresh_from_db()
        reopen_update_request(update_request, self.reviewer, "ملاحظة إعادة فتح وهمية")
        response = self.client.get(self.review_url)
        self.assertContains(response, NEEDS_EDIT_BANNER)
        self.assertContains(response, "ملاحظة إعادة فتح وهمية")
        self.assertNotContains(response, OLD_REJECTED_BANNER)
