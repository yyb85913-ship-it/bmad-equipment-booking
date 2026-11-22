from datetime import date, time

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from inventory.models import Equipment, Reservation, Slot, Student


class MyReservationsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        for username, equipment_name, start in (
            ("student-a", "A 的器材", 9),
            ("student-b", "B 的器材", 14),
        ):
            user = get_user_model().objects.create_user(username=username)
            student = Student.objects.create(user=user, name=username, class_name="1")
            equipment = Equipment.objects.create(name=equipment_name)
            slot = Slot.objects.create(
                equipment=equipment, date=date(2027, 1, 15),
                start=time(start), end=time(start + 1),
            )
            Reservation.objects.create(slot=slot, student=student)

    def test_shows_only_logged_in_students_pending_record(self):
        self.client.force_login(get_user_model().objects.get(username="student-a"))
        response = self.client.get(reverse("my-reservations"))
        self.assertContains(
            response, "<li>A 的器材 · 2027-01-15 · 09:00–10:00 · 待审核</li>", html=True
        )
        self.assertNotContains(response, "B 的器材")
        self.assertNotContains(response, "14:00–15:00")

    def test_requires_student_session(self):
        self.assertEqual(self.client.get(reverse("my-reservations")).status_code, 403)
