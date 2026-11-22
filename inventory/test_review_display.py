import json
from datetime import date
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from inventory.models import Reservation, ReservationStatus, Student


class ReviewDisplayTests(TestCase):
    fixtures = ["availability_demo"]

    def test_ac1_displays_seeded_statuses_and_corresponding_reviewers(self):
        student = Student.objects.get(user__username="availability-demo")
        user = student.user
        user.is_active = True
        user.save(update_fields=["is_active"])
        self.client.force_login(user)
        response = self.client.get(reverse("my-reservations"))
        for times, status, reviewer in (
            ("10:00–11:00", "驳回", "演示审核人"),
            ("11:00–12:00", "待审核", ""),
            ("12:00–13:00", "通过", "演示通过审核人"),
        ):
            with self.subTest(status=status):
                suffix = f" · 审核人：{reviewer}" if reviewer else ""
                self.assertContains(
                    response,
                    f"<li>演示器材 · 2027-01-16 · {times} · {status} · 演示学生 · 演示班{suffix}</li>",
                    html=True,
                )

    def test_ac2_fixture_load_rejects_inconsistent_reviewers(self):
        original = Reservation.objects.get(
            status=ReservationStatus.PENDING, slot__date=date(2027, 1, 16)
        )
        count = Reservation.objects.count()
        for status, reviewer in (
            (ReservationStatus.PENDING, "无效审核人"),
            (ReservationStatus.APPROVED, ""),
            (ReservationStatus.REJECTED, ""),
        ):
            with self.subTest(status=status):
                fixture = [{
                    "model": "inventory.reservation",
                    "pk": original.pk,
                    "fields": {
                        "slot": original.slot_id,
                        "student": original.student_id,
                        "submitted_at": original.submitted_at.isoformat(),
                        "status": status,
                        "reviewer": reviewer,
                    },
                }]
                with patch("sys.stdin", StringIO(json.dumps(fixture))):
                    with self.assertRaisesMessage(
                        IntegrityError, "reservation_reviewer_matches_status"
                    ):
                        call_command("loaddata", "-", format="json", verbosity=0)
                original.refresh_from_db()
                self.assertEqual(original.status, ReservationStatus.PENDING)
                self.assertEqual(original.reviewer, "")
                self.assertEqual(Reservation.objects.count(), count)
