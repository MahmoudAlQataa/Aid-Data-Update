"""TASK-44 (amendment 9.4): members section heading and the child-age message.

Fake data only. Failure cases first (TC-F82), then success cases (TC-S66).
Birth dates are relative to today so the tests do not go stale.
"""

import re
from datetime import date, timedelta

from django.http import QueryDict
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Family, Gender, HousingStatus, MaritalStatus, UpdateRequest
from .services import FormErrors, _parse_member_card
from .views import SESSION_FAMILY_KEY

NEW_CHILD_AGE_MESSAGE = (
    "هذا الفرد عمره أكبر من 15 سنة، فلا يُختار له طفل. "
    "إذا كان عنده حالة أخرى اخترها، وإلا احذف بطاقته."
)
OLD_CHILD_AGE_MESSAGE = "عمر الطفل يجب أن يكون 15 سنة أو أقل."
NEW_HEADING = "أضف هنا: كل طفل عمره 15 سنة أو أقل، وكل يتيم أو جريح أو شهيد أو حالة خاصة."
OLD_HEADING = "أفراد الأسرة ذوو الحالات"


def _years_before(day, years):
    try:
        return day.replace(year=day.year - years)
    except ValueError:  # 29 February in a non-leap year
        return day.replace(year=day.year - years, day=28)


def _sixteenth_birthday_today():
    """Birth date of a child who turns exactly 16 today."""
    return _years_before(timezone.localdate(), 16)


def _fifteen_years_eleven_months():
    """Birth date of a child aged 15 years and about 11 months today."""
    return _sixteenth_birthday_today() + timedelta(days=31)


class MembersSectionTests(TestCase):
    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.gender_female = Gender.objects.get(code="female")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="144000001",
            head_full_name="اسم وهمي للمهمة 44",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0591440001",
            family_size=5,
            housing_status=self.housing_tent,
            spouse_national_id="244000001",
            spouse_full_name="زوجة وهمية",
        )
        self.review_url = reverse("review")
        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

    def _payload(self, birth_date, **member_overrides):
        data = {
            "head_full_name": "اسم وهمي للمهمة 44",
            "head_gender": str(self.gender_male.id),
            "head_birth_date": "1980-01-01",
            "marital_status": str(self.marital_married.id),
            "mobile_1": "0591440001",
            "mobile_2": "",
            "family_size": "5",
            "male_children_count": "1",
            "female_children_count": "1",
            "housing_status": str(self.housing_tent.id),
            "spouse_national_id": "244000001",
            "spouse_full_name": "زوجة وهمية",
            "member_count": "1",
            "member_0_full_name": "طفل وهمي",
            "member_0_national_id": "344000001",
            "member_0_gender": str(self.gender_female.id),
            "member_0_is_child": "on",
            "member_0_birth_date": birth_date.isoformat(),
        }
        data.update({f"member_0_{k}": v for k, v in member_overrides.items()})
        return data

    # ---------- Failure cases (TC-F82) ----------

    def test_tc_f82_child_aged_16_today_rejected_with_message_in_card(self):
        response = self.client.post(
            self.review_url, self._payload(_sixteenth_birthday_today())
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())
        self.assertEqual(
            response.context["members"][0].field_errors,
            {"birth_date": [NEW_CHILD_AGE_MESSAGE]},
        )
        html = response.content.decode()
        self.assertRegex(
            html,
            r'name="member_0_birth_date"[^>]*>\s*<p class="field-error">'
            + re.escape(NEW_CHILD_AGE_MESSAGE)
            + "</p>",
        )
        self.assertContains(response, 'class="member-card has-errors"')
        self.assertNotContains(response, OLD_CHILD_AGE_MESSAGE)

    def test_tc_f82_child_age_rule_is_unchanged_one_day_after_sixteen(self):
        response = self.client.post(
            self.review_url,
            self._payload(_sixteenth_birthday_today() - timedelta(days=1)),
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())
        self.assertContains(response, NEW_CHILD_AGE_MESSAGE)

    def test_tc_f82_future_birth_date_keeps_its_own_message(self):
        future = timezone.localdate() + timedelta(days=2)
        response = self.client.post(self.review_url, self._payload(future))
        self.assertEqual(response.status_code, 200)
        self.assertFalse(UpdateRequest.objects.filter(family=self.family).exists())
        self.assertNotContains(response, NEW_CHILD_AGE_MESSAGE)
        self.assertContains(response, "بعد تاريخ اليوم")

    def test_tc_f82_admin_wording_is_unchanged(self):
        post = QueryDict(mutable=True)
        post.update(self._payload(_sixteenth_birthday_today()))
        errors = FormErrors()
        _parse_member_card(post, 0, errors, set())
        self.assertEqual(list(errors), [f"الفرد #1: {OLD_CHILD_AGE_MESSAGE}"])

    # ---------- Success cases (TC-S66) ----------

    def test_tc_s66_child_aged_15_years_11_months_is_accepted(self):
        response = self.client.post(
            self.review_url, self._payload(_fifteen_years_eleven_months())
        )
        self.assertRedirects(response, self.review_url)
        request = UpdateRequest.objects.get(family=self.family)
        self.assertEqual(request.status, UpdateRequest.Status.PENDING)
        member = request.members.get()
        self.assertTrue(member.is_child)
        self.assertEqual(member.birth_date, _fifteen_years_eleven_months())

    def test_tc_s66_new_heading_and_warning_show(self):
        response = self.client.get(self.review_url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, NEW_HEADING)
        self.assertContains(response, 'id="members-heading"')
        self.assertNotContains(response, OLD_HEADING)
        self.assertContains(response, "الأبناء الأصحاء الأكبر من 15 سنة")

    def test_tc_s66_birth_date_box_hidden_until_child_or_orphan_chosen(self):
        response = self.client.get(self.review_url)
        html = response.content.decode()
        template = html.split('id="member-card-template"', 1)[1]
        self.assertRegex(template, r'class="conditional-box hidden" data-box="birth"')
        self.assertRegex(template, r'<input type="checkbox" data-name="is_child">')
        self.assertIn(
            'toggleBox(card.querySelector(\'[data-box="birth"]\'), '
            "orphanCb.checked || childCb.checked);",
            html,
        )
