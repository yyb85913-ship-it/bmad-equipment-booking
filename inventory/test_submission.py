from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from inventory.models import Reservation, ReservationStatus, Slot, Student
class SubmissionValidationTests(TestCase):
    fixtures = ["availability_demo"]

    @classmethod
    def setUpTestData(cls):
        cls.user = get_user_model().objects.create_user(username="student-a")
        cls.student = Student.objects.create(user=cls.user, name="A", class_name="1")
        cls.other = Student.objects.exclude(pk=cls.student.pk).get()
        cls.slot = Slot.objects.get(pk=101)

    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.force_login(self.user)
        self.initial_count = Reservation.objects.count()

    def get_csrf_token(self):
        response = self.client.get(reverse("availability"), {"date": self.slot.date})
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        return self.client.cookies[settings.CSRF_COOKIE_NAME].value

    def post(self, data, token=True):
        if token is True:
            token = self.get_csrf_token()
        return self.client.post(
            reverse("submit-reservation"),
            {**data, **({} if token is None else {"csrfmiddlewaretoken": token})},
        )

    def test_ac1_rejects_missing_malformed_and_unknown_slot(self):
        for data in ({}, {"slot_id": "abc"}, {"slot_id": 999999}):
            with self.subTest(data=data):
                response = self.post(data)
                self.assertEqual(response.status_code, 400)
                self.assertIn("slot_id", response.json()["errors"])
                self.assertEqual(Reservation.objects.count(), self.initial_count)

    def test_ac2_validates_slot_and_uses_session_student(self):
        response = self.post({"slot_id": self.slot.pk, "student_id": self.other.pk})
        self.assertRedirects(
            response, reverse("my-reservations"), fetch_redirect_response=False
        )
        self.assertEqual(Reservation.objects.get(slot=self.slot).student, self.student)

    def test_creates_pending_reservation_and_redirects_to_own_record(self):
        response = self.post({"slot_id": self.slot.pk})
        self.assertRedirects(
            response, reverse("my-reservations"), fetch_redirect_response=False
        )
        self.assertEqual(Reservation.objects.count(), self.initial_count + 1)
        reservation = Reservation.objects.get(slot=self.slot)
        self.assertEqual(reservation.student, self.student)
        self.assertEqual(reservation.status, ReservationStatus.PENDING)
        self.assertIsNotNone(reservation.submitted_at)
        self.assertEqual(reservation.reviewer, "")

        listing = self.client.get(response["Location"])
        self.assertContains(
            listing,
            "<li>演示器材 · 2027-01-16 · 09:00–10:00 · 待审核</li>",
            html=True,
        )
        self.assertNotContains(listing, "10:00–11:00")
        availability = self.client.get(reverse("availability"), {"date": self.slot.date})
        self.assertNotContains(availability, "09:00–10:00")
        self.assertContains(availability, "10:00–11:00")

    def test_ac3_rejects_anonymous_request_even_with_csrf(self):
        token = self.get_csrf_token()
        self.client.logout()
        self.client.cookies[settings.CSRF_COOKIE_NAME] = token
        self.assertEqual(self.post({"slot_id": self.slot.pk}, token=token).status_code, 403)
        self.assertEqual(Reservation.objects.count(), self.initial_count)

    def test_ac3_rejects_missing_and_invalid_csrf_for_logged_in_student(self):
        valid_token = self.get_csrf_token()
        for token in (None, "x" * len(valid_token)):
            with self.subTest(token=token):
                self.assertEqual(
                    self.post({"slot_id": self.slot.pk}, token=token).status_code, 403
                )
                self.assertEqual(Reservation.objects.count(), self.initial_count)

    def test_rejects_authenticated_user_without_student_profile(self):
        self.client.force_login(get_user_model().objects.create_user(username="staff"))
        self.assertEqual(self.post({"slot_id": self.slot.pk}).status_code, 403)
        self.assertEqual(Reservation.objects.count(), self.initial_count)
