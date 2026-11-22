from django.contrib.auth import get_user_model
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.test import Client, TestCase, override_settings
from django.urls import path
from django.views.decorators.http import require_POST

from inventory.models import Reservation, Slot, Student
from inventory.submission import ReservationSubmissionForm, student_from_session


@require_POST
def validate_submission(request):
    student = student_from_session(request)
    form = ReservationSubmissionForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)
    return JsonResponse({"student": student.pk, "slot": form.cleaned_data["slot_id"].pk})


urlpatterns = [
    path("test-token", lambda request: JsonResponse({"token": get_token(request)})),
    path("test-validation", validate_submission),
]


@override_settings(ROOT_URLCONF=__name__)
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

    def post(self, data, token=True):
        if token is True:
            token = self.client.get("/test-token").json()["token"]
        headers = {} if token is None else {"X-CSRFToken": token}
        return self.client.post("/test-validation", data, headers=headers)

    def test_ac1_rejects_missing_malformed_and_unknown_slot(self):
        for data in ({}, {"slot_id": "abc"}, {"slot_id": 999999}):
            with self.subTest(data=data):
                response = self.post(data)
                self.assertEqual(response.status_code, 400)
                self.assertIn("slot_id", response.json()["errors"])
                self.assertEqual(Reservation.objects.count(), self.initial_count)

    def test_ac2_validates_slot_and_uses_session_student(self):
        response = self.post({"slot_id": self.slot.pk, "student_id": self.other.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"student": self.student.pk, "slot": self.slot.pk})

    def test_ac3_rejects_anonymous_request_even_with_csrf(self):
        self.client.logout()
        self.assertEqual(self.post({"slot_id": self.slot.pk}).status_code, 403)
        self.assertEqual(Reservation.objects.count(), self.initial_count)

    def test_ac3_rejects_missing_and_invalid_csrf_for_logged_in_student(self):
        valid_token = self.client.get("/test-token").json()["token"]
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
