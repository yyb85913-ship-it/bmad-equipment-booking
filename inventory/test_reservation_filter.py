import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.models import Reservation, ReservationStatus, Slot, Student


class ReservationFilterTests(TestCase):
    fixtures = ["availability_demo"]

    @classmethod
    def setUpTestData(cls):
        cls.student = Student.objects.get(user__username="availability-demo")
        user = cls.student.user
        user.is_active = True
        user.save(update_fields=["is_active"])

        other_user = get_user_model().objects.create_user(username="student-b")
        other = Student.objects.create(user=other_user, name="学生乙", class_name="乙班")
        cls.other_record = Reservation.objects.create(
            student=other,
            slot=Slot.objects.get(pk=101),
            status=ReservationStatus.APPROVED,
            reviewer="乙的审核人",
        )

    def setUp(self):
        self.client.force_login(self.student.user)
        self.url = reverse("my-reservations")
        self.own = Reservation.objects.filter(student=self.student).order_by(
            "-submitted_at", "-pk"
        )

    def assert_filtered_list(self, response, expected):
        self.assertEqual(response.status_code, 200)
        self.assertQuerySetEqual(response.context["reservations"], expected)
        self.assertContains(response, "<li>", count=len(expected))
        self.assertNotContains(response, "学生乙")
        self.assertNotContains(response, "乙班")
        self.assertNotContains(response, "乙的审核人")

    def test_ac1_default_and_explicit_all_include_all_own_records(self):
        self.assertEqual(self.own.count(), 4)
        for params in ({}, {"status": ""}):
            with self.subTest(params=params):
                response = self.client.get(self.url, params)
                self.assert_filtered_list(response, self.own)
                self.assertContains(response, '<option value="" selected>全部</option>', html=True)

    def test_ac1_filters_each_status_preserving_fields_and_selection(self):
        for status, label in ReservationStatus.choices:
            with self.subTest(status=status):
                response = self.client.get(self.url, {"status": status})
                expected = self.own.filter(status=status)
                self.assertTrue(expected.exists())
                self.assert_filtered_list(response, expected)
                self.assertContains(
                    response, f'<option value="{status}" selected>{label}</option>', html=True
                )
                for record in expected:
                    slot = record.slot
                    reviewer = f" · 审核人：{record.reviewer}" if record.reviewer else ""
                    self.assertContains(
                        response,
                        f"<li>{slot.equipment.name} · {slot.date} · "
                        f"{slot.start:%H:%M}–{slot.end:%H:%M} · {label} · "
                        f"演示学生 · 演示班{reviewer}</li>",
                        html=True,
                    )

    def test_ac2_empty_when_only_another_student_matches(self):
        self.own.filter(status=ReservationStatus.APPROVED).delete()
        self.assertTrue(Reservation.objects.filter(pk=self.other_record.pk).exists())
        response = self.client.get(self.url, {"status": ReservationStatus.APPROVED})
        self.assert_filtered_list(response, [])
        self.assertContains(response, "没有符合该审核状态的预约记录")
        self.assertContains(response, f'<a href="{self.url}">查看全部预约</a>', html=True)
        cleared = self.client.get(self.url)
        self.assert_filtered_list(cleared, self.own)
        self.assertContains(cleared, '<option value="" selected>全部</option>', html=True)

    def test_ac3_unknown_status_falls_back_to_all_own_records(self):
        response = self.client.get(self.url, {"status": "unknown"})
        self.assert_filtered_list(response, self.own)
        self.assertContains(response, '<option value="" selected>全部</option>', html=True)
        self.assertContains(response, "无效的审核状态，已显示全部本人预约")

    def test_identity_parameters_do_not_change_results_for_any_filter(self):
        for status in (None, *ReservationStatus.values, "unknown"):
            if status in ReservationStatus.values:
                reviewer = "" if status == ReservationStatus.PENDING else "乙的审核人"
                Reservation.objects.filter(pk=self.other_record.pk).update(
                    status=status, reviewer=reviewer
                )
            params = {} if status is None else {"status": status}
            baseline = self.client.get(self.url, params)
            expected = self.own
            if status in ReservationStatus.values:
                expected = expected.filter(status=status)
            self.assert_filtered_list(baseline, expected)

            for identity in (
                {"student_id": self.other_record.student_id},
                {"reservation_id": self.other_record.pk},
                {
                    "student_id": self.other_record.student_id,
                    "reservation_id": self.other_record.pk,
                },
            ):
                with self.subTest(status=status, identity=identity):
                    response = self.client.get(self.url, {**params, **identity})
                    self.assert_filtered_list(response, expected)
                    # The logout form masks its CSRF token on every render.
                    csrf_input = rb'(name="csrfmiddlewaretoken" value=")[^"]+"'
                    self.assertEqual(
                        re.sub(csrf_input, rb'\1"', response.content),
                        re.sub(csrf_input, rb'\1"', baseline.content),
                    )

    def test_availability_hides_other_students_reservation_information(self):
        response = self.client.get(
            reverse("availability"), {"date": self.other_record.slot.date}
        )
        self.assertContains(response, "10:00–11:00")
        self.assertNotContains(response, "09:00–10:00")
        for marker in ("学生乙", "乙班", "乙的审核人"):
            with self.subTest(marker=marker):
                self.assertNotContains(response, marker)
