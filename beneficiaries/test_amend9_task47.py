"""Tests for amendment 9.7: reopening an approved request (TASK-47). Fake data only."""

from datetime import date

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from .models import (
    Family,
    FamilyMember,
    Gender,
    HousingStatus,
    MaritalStatus,
    UpdateRequest,
    UpdateRequestMember,
)
from .services import approve_update_request, reopen_update_request
from .views import SESSION_FAMILY_KEY


class ReopenApprovedRequestTests(TestCase):
    def setUp(self):
        self.gender_male = Gender.objects.get(code="male")
        self.marital_married = MaritalStatus.objects.get(code="married")
        self.housing_tent = HousingStatus.objects.get(code="tent")
        self.housing_rented = HousingStatus.objects.get(code="rented")
        self.reviewer = get_user_model().objects.create_user(
            username="reopen_reviewer",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.second_reviewer = get_user_model().objects.create_user(
            username="reopen_reviewer_2",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.regular_user = get_user_model().objects.create_user(
            username="reopen_regular",
            password="StrongPassword123!",
            is_staff=False,
        )
        self.family = Family.objects.create(
            head_national_id="947000001",
            head_full_name="أسرة تجريبية قديمة",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0594700001",
            family_size=4,
            housing_status=self.housing_tent,
            spouse_national_id="967000001",
            spouse_full_name="زوجة تجريبية",
        )
        FamilyMember.objects.create(
            family=self.family,
            national_id="977000001",
            full_name="طفل تجريبي قديم",
            is_child=True,
            birth_date=date(2019, 4, 1),
        )
        self.update_request = UpdateRequest.objects.create(
            family=self.family,
            head_full_name="أسرة تجريبية معدلة",
            head_gender=self.gender_male,
            marital_status=self.marital_married,
            mobile_1="0594700001",
            family_size=5,
            male_children_count=2,
            female_children_count=1,
            housing_status=self.housing_rented,
            spouse_national_id="967000001",
            spouse_full_name="زوجة تجريبية",
            status=UpdateRequest.Status.PENDING,
        )
        UpdateRequestMember.objects.create(
            update_request=self.update_request,
            national_id="977000002",
            full_name="طفل تجريبي جديد",
            is_child=True,
            birth_date=date(2022, 1, 15),
        )
        self.reopen_url = reverse(
            "dashboard_request_reopen", kwargs={"request_id": self.update_request.id}
        )

    def _approve(self):
        approve_update_request(self.update_request, self.reviewer)
        self.update_request.refresh_from_db()

    def _family_snapshot(self):
        self.family.refresh_from_db()
        return (
            self.family.head_full_name,
            self.family.family_size,
            self.family.housing_status_id,
            self.family.last_updated_by_id,
            list(
                self.family.members.order_by("national_id").values_list(
                    "national_id", "full_name"
                )
            ),
        )

    # --- Failure cases first ---

    def test_tc_f85_reopen_without_note_or_too_long_note_is_rejected(self):
        self._approve()
        reviewed_at = self.update_request.reviewed_at

        for bad_note in ["", "   ", "x" * 1001]:
            with self.assertRaises(ValidationError):
                reopen_update_request(self.update_request, self.second_reviewer, bad_note)

        self.client.force_login(self.second_reviewer)
        for bad_note in ["", "   ", "x" * 1001]:
            res = self.client.post(self.reopen_url, {"reopen_note": bad_note})
            self.assertEqual(res.status_code, 400)
            self.assertFalse(res.json()["ok"])
            self.assertTrue(res.json()["errors"])
        res_missing = self.client.post(self.reopen_url)
        self.assertEqual(res_missing.status_code, 400)

        self.update_request.refresh_from_db()
        self.assertEqual(self.update_request.status, UpdateRequest.Status.APPROVED)
        self.assertEqual(self.update_request.rejection_note, "")
        self.assertEqual(self.update_request.reviewed_by, self.reviewer)
        self.assertEqual(self.update_request.reviewed_at, reviewed_at)

    def test_tc_f86_reopen_pending_or_rejected_request_is_rejected(self):
        for status in [UpdateRequest.Status.PENDING, UpdateRequest.Status.REJECTED]:
            self.update_request.status = status
            self.update_request.rejection_note = ""
            self.update_request.save()
            with self.assertRaises(ValidationError):
                reopen_update_request(self.update_request, self.reviewer, "ملاحظة")

            self.client.force_login(self.reviewer)
            res = self.client.post(self.reopen_url, {"reopen_note": "ملاحظة"})
            self.assertEqual(res.status_code, 400)
            self.assertFalse(res.json()["ok"])
            self.update_request.refresh_from_db()
            self.assertEqual(self.update_request.status, status)
            self.assertEqual(self.update_request.rejection_note, "")

    def test_tc_f86_reopen_endpoint_get_405_and_staff_only(self):
        self._approve()

        res_anon = self.client.post(self.reopen_url, {"reopen_note": "ملاحظة"})
        self.assertEqual(res_anon.status_code, 302)
        self.assertIn(reverse("dashboard_login"), res_anon.url)

        self.client.force_login(self.regular_user)
        res_non_staff = self.client.post(self.reopen_url, {"reopen_note": "ملاحظة"})
        self.assertEqual(res_non_staff.status_code, 403)

        self.client.force_login(self.reviewer)
        self.assertEqual(self.client.get(self.reopen_url).status_code, 405)
        self.assertEqual(
            self.client.post(
                reverse("dashboard_request_reopen", kwargs={"request_id": 999999}),
                {"reopen_note": "ملاحظة"},
            ).status_code,
            404,
        )

        self.update_request.refresh_from_db()
        self.assertEqual(self.update_request.status, UpdateRequest.Status.APPROVED)

    # --- Success cases ---

    def test_tc_s69_reopen_approved_request_saves_note_reviewer_time_and_keeps_family(self):
        self._approve()
        first_reviewed_at = self.update_request.reviewed_at
        family_before = self._family_snapshot()
        self.assertEqual(family_before[0], "أسرة تجريبية معدلة")

        reopened = reopen_update_request(
            self.update_request, self.second_reviewer, "  يرجى إضافة الطفل الثاني  "
        )
        self.assertEqual(reopened.status, UpdateRequest.Status.REJECTED)
        self.assertEqual(reopened.get_status_display(), "مرفوض — يرجى التعديل")
        self.assertEqual(reopened.rejection_note, "يرجى إضافة الطفل الثاني")
        self.assertEqual(reopened.reviewed_by, self.second_reviewer)
        self.assertIsNotNone(reopened.reviewed_at)
        self.assertGreaterEqual(reopened.reviewed_at, first_reviewed_at)
        self.assertEqual(reopened.members.count(), 1)
        self.assertEqual(self._family_snapshot(), family_before)

    def test_tc_s69_reopen_endpoint_returns_json_and_keeps_family(self):
        self._approve()
        family_before = self._family_snapshot()

        self.client.force_login(self.second_reviewer)
        res = self.client.post(self.reopen_url, {"reopen_note": "x" * 1000})
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()["ok"])

        self.update_request.refresh_from_db()
        self.assertEqual(self.update_request.status, UpdateRequest.Status.REJECTED)
        self.assertEqual(self.update_request.rejection_note, "x" * 1000)
        self.assertEqual(self.update_request.reviewed_by, self.second_reviewer)
        self.assertEqual(self._family_snapshot(), family_before)

    def test_tc_s69_requests_page_renders_reopen_controls(self):
        self.client.force_login(self.reviewer)
        res = self.client.get(reverse("dashboard_requests"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'id="btn-open-reopen"')
        self.assertContains(res, 'id="req-reopen-note"')
        self.assertContains(res, "إعادة فتح الطلب")
        self.assertContains(res, "/reopen/")

    def test_tc_s70_beneficiary_sees_rejected_state_and_resubmits_to_pending(self):
        self._approve()
        reopen_update_request(self.update_request, self.second_reviewer, "يرجى إضافة الطفل الثاني")

        session = self.client.session
        session[SESSION_FAMILY_KEY] = self.family.id
        session.save()

        get_res = self.client.get(reverse("review"))
        self.assertEqual(get_res.status_code, 200)
        self.assertContains(get_res, "مرفوض — يرجى التعديل")
        self.assertContains(get_res, "يرجى إضافة الطفل الثاني")
        self.assertContains(get_res, 'id="rejection-note-banner"')
        self.assertContains(get_res, "أسرة تجريبية معدلة")
        self.assertContains(get_res, "طفل تجريبي جديد")

        post_res = self.client.post(
            reverse("review"),
            {
                "head_full_name": "أسرة تجريبية بعد التصحيح",
                "head_gender": str(self.gender_male.id),
                "head_birth_date": "1980-01-01",
                "marital_status": str(self.marital_married.id),
                "mobile_1": "0594700001",
                "mobile_2": "",
                "family_size": "4",
                "male_children_count": "1",
                "female_children_count": "1",
                "housing_status": str(self.housing_rented.id),
                "spouse_national_id": "967000001",
                "spouse_full_name": "زوجة تجريبية",
                "member_count": "0",
            },
        )
        self.assertRedirects(post_res, reverse("review"))

        self.update_request.refresh_from_db()
        self.assertEqual(self.update_request.status, UpdateRequest.Status.PENDING)
        self.assertEqual(self.update_request.rejection_note, "")
        self.assertIsNone(self.update_request.reviewed_by)
        self.assertIsNone(self.update_request.reviewed_at)
        self.assertEqual(self.update_request.head_full_name, "أسرة تجريبية بعد التصحيح")

        # The approved Family data stays as it was until the new request is approved.
        self.family.refresh_from_db()
        self.assertEqual(self.family.head_full_name, "أسرة تجريبية معدلة")
