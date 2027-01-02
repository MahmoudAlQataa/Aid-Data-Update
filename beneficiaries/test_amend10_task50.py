"""Tests for amendment 10.2: error messages in the admin modals (TASK-50). Fake data only."""

import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Family, Gender, HousingStatus, MaritalStatus, UpdateRequest


def _box(html, box_id):
    """Return the markup of the <div id=box_id> block up to its closing buttons row."""
    start = html.index(f'id="{box_id}"')
    end = html.index("</div>\n            </div>", start)
    return html[start:end]


class AdminModalErrorsBaseTests(TestCase):
    def setUp(self):
        self.reviewer = get_user_model().objects.create_user(
            username="amend10_task50",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.client.force_login(self.reviewer)
        self.gender = Gender.objects.get(code="male")
        self.married = MaritalStatus.objects.get(code="married")
        self.housing = HousingStatus.objects.get(code="tent")
        self.family = Family.objects.create(
            head_national_id="950500001",
            head_full_name="أسرة وهمية للمهمة 50",
            head_gender=self.gender,
            marital_status=self.married,
            mobile_1="0595050001",
            family_size=3,
            housing_status=self.housing,
        )

    def _make_request(self, status):
        return UpdateRequest.objects.create(
            family=self.family,
            head_full_name=self.family.head_full_name,
            head_gender=self.gender,
            marital_status=self.married,
            mobile_1=self.family.mobile_1,
            family_size=3,
            housing_status=self.housing,
            status=status,
        )


class RequestModalErrorPlacementTests(AdminModalErrorsBaseTests):
    """TC-F90: reject/reopen errors show inside the box the admin is using."""

    def _page(self):
        response = self.client.get(reverse("dashboard_requests"))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def test_top_alert_box_removed_from_request_modal(self):
        self.assertNotIn('id="req-modal-alert-box"', self._page())

    def test_each_action_box_has_its_own_error_line(self):
        html = self._page()
        self.assertIn('id="req-reject-error"', _box(html, "req-reject-form-box"))
        self.assertIn('id="req-reopen-error"', _box(html, "req-reopen-form-box"))
        self.assertIn('id="req-approve-error"', _box(html, "req-approve-confirm-box"))

    def test_empty_reopen_note_error_goes_to_reopen_box(self):
        html = self._page()
        self.assertIn(
            'showBoxError(reopenErrorEl, "ملاحظة إعادة فتح الطلب إجبارية.")', html
        )

    def test_server_errors_go_to_their_boxes(self):
        html = self._page()
        self.assertIn("showBoxError(rejectErrorEl, msg)", html)
        self.assertIn("showBoxError(reopenErrorEl, msg)", html)
        self.assertNotIn("showAlert(", html)

    def test_empty_reopen_note_keeps_status(self):
        approved = self._make_request(UpdateRequest.Status.APPROVED)
        response = self.client.post(
            reverse("dashboard_request_reopen", kwargs={"request_id": approved.id}),
            {"reopen_note": "   "},
        )
        self.assertEqual(response.status_code, 400)
        self.assertTrue(response.json()["errors"])
        approved.refresh_from_db()
        self.assertEqual(approved.status, UpdateRequest.Status.APPROVED)

    def test_server_error_on_reject_keeps_status(self):
        approved = self._make_request(UpdateRequest.Status.APPROVED)
        response = self.client.post(
            reverse("dashboard_request_reject", kwargs={"request_id": approved.id}),
            {"rejection_note": "ملاحظة"},
        )
        self.assertEqual(response.status_code, 400)
        self.assertTrue(response.json()["errors"])
        approved.refresh_from_db()
        self.assertEqual(approved.status, UpdateRequest.Status.APPROVED)


class FamilyModalErrorsTests(AdminModalErrorsBaseTests):
    """TC-F91 and TC-S73: family form errors near the save button, add-mode title."""

    def _page(self):
        response = self.client.get(reverse("dashboard_home"))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def _form_data(self, **overrides):
        data = {
            "head_national_id": "950500099",
            "head_full_name": "أسرة وهمية جديدة",
            "head_gender": str(self.gender.id),
            "marital_status": str(self.married.id),
            "mobile_1": "0595050099",
            "family_size": "3",
            "housing_status": str(self.housing.id),
            "spouse_national_id": "950500098",
            "spouse_full_name": "زوجة وهمية",
        }
        data.update(overrides)
        return data

    def test_form_error_box_sits_before_save_button(self):
        html = self._page()
        form_start = html.index('id="modal-edit-form"')
        error_box = html.index('id="modal-form-error-box"', form_start)
        save_button = html.index('id="btn-save-edit"', form_start)
        self.assertLess(error_box, save_button)

    def test_save_errors_use_form_error_box(self):
        html = self._page()
        self.assertRegex(html, r"showFormErrors\(`<ul[^`]*\$\{list\}</ul>`\)")

    def test_create_mode_section_title_has_no_edit_word(self):
        html = self._page()
        match = re.search(r'const CREATE_SECTION_TITLE = "([^"]+)";', html)
        self.assertIsNotNone(match)
        self.assertNotIn("تعديل", match.group(1))
        self.assertIn("editSectionTitle.textContent = CREATE_SECTION_TITLE;", html)
        self.assertIn("editSectionTitle.textContent = EDIT_SECTION_TITLE;", html)

    def test_bad_spouse_id_error_ends_with_period(self):
        response = self.client.post(
            reverse("dashboard_family_create"),
            self._form_data(spouse_national_id="12"),
        )
        self.assertEqual(response.status_code, 400)
        errors = response.json()["errors"]
        spouse_errors = [e for e in errors if "هوية الزوج/الزوجة" in e]
        self.assertEqual(len(spouse_errors), 1)
        self.assertTrue(spouse_errors[0].endswith("."))
        self.assertFalse(Family.objects.filter(head_national_id="950500099").exists())

    def test_valid_create_still_works(self):
        response = self.client.post(reverse("dashboard_family_create"), self._form_data())
        self.assertEqual(response.status_code, 201)
        self.assertTrue(Family.objects.filter(head_national_id="950500099").exists())

    def test_valid_update_still_works(self):
        response = self.client.post(
            reverse("dashboard_family_update", kwargs={"family_id": self.family.id}),
            self._form_data(head_national_id=self.family.head_national_id, family_size="4"),
        )
        self.assertEqual(response.status_code, 200)
        self.family.refresh_from_db()
        self.assertEqual(self.family.family_size, 4)
