from datetime import date, time

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.models import Equipment, Reservation, ReservationStatus, Slot, Student


class MyReservationsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for username, name, class_name, equipment_name, start in (
            ("student-a", "学生甲", "甲班", "A 的器材", 9),
            ("student-b", "学生乙", "乙班", "B 的器材", 14),
        ):
            user = get_user_model().objects.create_user(username=username)
            student = Student.objects.create(user=user, name=name, class_name=class_name)
            equipment = Equipment.objects.create(name=equipment_name)
            slot = Slot.objects.create(
                equipment=equipment, date=date(2027, 1, 15),
                start=time(start), end=time(start + 1),
            )
            Reservation.objects.create(slot=slot, student=student)

    def test_shows_only_logged_in_students_pending_record(self):
        user = get_user_model().objects.get(username="student-a")
        self.client.force_login(user)
        response = self.client.get(reverse("my-reservations"))
        self.assertQuerySetEqual(
            response.context["reservations"], Reservation.objects.filter(student=user.student)
        )
        self.assertContains(response, "<li>", count=1)
        self.assertContains(
            response,
            "<li>A 的器材 · 2027-01-15 · 09:00–10:00 · 待审核 · 学生甲 · 甲班</li>",
            html=True,
        )
        self.assertNotContains(response, "B 的器材")
        self.assertNotContains(response, "14:00–15:00")

    def test_student_without_reservations_sees_empty_list(self):
        user = get_user_model().objects.create_user(username="student-c")
        Student.objects.create(user=user, name="学生丙", class_name="丙班")
        self.client.force_login(user)
        response = self.client.get(reverse("my-reservations"))
        self.assertContains(response, "暂无预约记录")
        self.assertNotContains(response, "<li>")
        self.assertQuerySetEqual(response.context["reservations"], [])

    def test_requires_student_session(self):
        for params in ({}, {"status": ReservationStatus.PENDING}, {"status": "unknown"}):
            with self.subTest(params=params):
                response = self.client.get(reverse("my-reservations"), params)
                self.assertEqual(response.status_code, 403)
                self.assertNotContains(response, "A 的器材", status_code=403)
                self.assertNotContains(response, "B 的器材", status_code=403)
                self.assertIsNone(response.context)
