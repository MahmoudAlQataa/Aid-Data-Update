"""Tests for amendment 10.1: admin dates and times in Gaza time, 12-hour format (TASK-49). Fake data only."""

import os
import re
from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Family, Gender, HousingStatus, MaritalStatus, UpdateRequest
from .services import format_admin_datetime

# 12:30 UTC on 2027-01-02 is 14:30 in Asia/Gaza (UTC+2 in winter).
AFTERNOON_UTC = datetime(2027, 1, 2, 12, 30, tzinfo=dt_timezone.utc)
MORNING_UTC = datetime(2027, 1, 2, 7, 5, tzinfo=dt_timezone.utc)
ADMIN_FORMAT = re.compile(r"^\d{4}-\d{2}-\d{2} (0[1-9]|1[0-2]):[0-5]\d (AM|PM)$")


class FormatAdminDatetimeTests(TestCase):
    def test_empty_value_returns_empty_string(self):
        self.assertEqual(format_admin_datetime(None), "")

    def test_afternoon_in_gaza_time_with_pm(self):
        self.assertEqual(format_admin_datetime(AFTERNOON_UTC), "2027-01-02 02:30 PM")

    def test_morning_with_am(self):
        self.assertEqual(format_admin_datetime(MORNING_UTC), "2027-01-02 09:05 AM")

    def test_noon_and_midnight(self):
        noon_gaza = datetime(2027, 1, 2, 10, 0, tzinfo=dt_timezone.utc)
        midnight_gaza = datetime(2027, 1, 1, 22, 0, tzinfo=dt_timezone.utc)
        self.assertEqual(format_admin_datetime(noon_gaza), "2027-01-02 12:00 PM")
        self.assertEqual(format_admin_datetime(midnight_gaza), "2027-01-02 12:00 AM")


class AdminDatetimeDisplayTests(TestCase):
    def setUp(self):
        self.reviewer = get_user_model().objects.create_user(
            username="amend10_reviewer",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.client.force_login(self.reviewer)
        gender = Gender.objects.get(code="male")
        marital = MaritalStatus.objects.get(code="married")
        housing = HousingStatus.objects.get(code="tent")
        self.families = []
        for index in range(3):
            self.families.append(
                Family.objects.create(
                    head_national_id=f"94910000{index}",
                    head_full_name=f"أسرة وهمية {index}",
                    head_gender=gender,
                    marital_status=marital,
                    mobile_1=f"059491000{index}",
                    family_size=2,
                    housing_status=housing,
                )
            )

        def make_request(family, status):
            return UpdateRequest.objects.create(
                family=family,
                head_full_name=family.head_full_name,
                head_gender=gender,
                marital_status=marital,
                mobile_1=family.mobile_1,
                family_size=2,
                housing_status=housing,
                status=status,
            )

        self.pending = make_request(self.families[0], UpdateRequest.Status.PENDING)
        self.approved = make_request(self.families[1], UpdateRequest.Status.APPROVED)
        self.rejected = make_request(self.families[2], UpdateRequest.Status.REJECTED)
        UpdateRequest.objects.filter(pk=self.pending.pk).update(submitted_at=AFTERNOON_UTC)
        UpdateRequest.objects.filter(pk=self.approved.pk).update(
            submitted_at=MORNING_UTC,
            reviewed_at=AFTERNOON_UTC,
            reviewed_by=self.reviewer,
        )
        # Rejected without reviewed_at: the table falls back to updated_at.
        UpdateRequest.objects.filter(pk=self.rejected.pk).update(
            reviewed_at=None, updated_at=MORNING_UTC
        )

    def _table(self, tab):
        response = self.client.get(reverse("dashboard_requests"), {"tab": tab})
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    # TC-F88
    def test_approved_tab_shows_reviewed_at(self):
        html = self._table("approved")
        self.assertIn("2027-01-02 02:30 PM", html)

    def test_rejected_tab_falls_back_to_updated_at(self):
        html = self._table("rejected")
        self.assertIn("2027-01-02 09:05 AM", html)

    # TC-F89 / TC-S72
    def test_pending_tab_uses_gaza_time_and_english_suffix(self):
        html = self._table("pending")
        self.assertIn("2027-01-02 02:30 PM", html)
        self.assertNotIn("2027-01-02 12:30", html)

    def test_request_detail_json_uses_new_format(self):
        response = self.client.get(
            reverse("dashboard_request_detail", kwargs={"request_id": self.approved.id})
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        data = payload.get("request", payload)
        self.assertEqual(data["submitted_at"], "2027-01-02 09:05 AM")
        self.assertEqual(data["reviewed_at"], "2027-01-02 02:30 PM")

    def test_pending_request_detail_json_has_empty_reviewed_at(self):
        response = self.client.get(
            reverse("dashboard_request_detail", kwargs={"request_id": self.pending.id})
        )
        payload = response.json()
        data = payload.get("request", payload)
        self.assertEqual(data["submitted_at"], "2027-01-02 02:30 PM")
        self.assertEqual(data["reviewed_at"], "")


class AdminAccountDatetimeTests(TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"ADMIN_USERNAME": "amend10_primary"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.admin = get_user_model().objects.create_user(
            username="amend10_primary",
            password="StrongPassword123!",
            is_staff=True,
        )
        self.client.force_login(self.admin)

    def test_settings_page_shows_account_time_in_new_format(self):
        reviewer = get_user_model().objects.create_user(
            username="amend10_other",
            password="StrongPassword123!",
            is_staff=True,
        )
        get_user_model().objects.filter(pk=reviewer.pk).update(date_joined=AFTERNOON_UTC)
        response = self.client.get(reverse("dashboard_settings"), {"tab": "accounts"})
        html = response.content.decode()
        self.assertIn("2027-01-02 02:30 PM", html)
        self.assertNotIn("2027-01-02 12:30", html)
        self.assertNotIn("2027-01-02 14:30", html)

    def test_create_account_response_uses_new_format(self):
        response = self.client.post(
            reverse("dashboard_account_create"),
            {"username": "amend10_new", "password": "StrongPassword123!"},
        )
        self.assertEqual(response.status_code, 201)
        shown = response.json()["account"]["date_joined"]
        self.assertRegex(shown, ADMIN_FORMAT)
        user = get_user_model().objects.get(username="amend10_new")
        self.assertEqual(shown, format_admin_datetime(user.date_joined))
        self.assertNotIn("ص", shown)
        self.assertNotIn("م", shown)
