from django.test import TestCase
from django.urls import reverse

from inventory.models import Reservation, ReservationStatus


class AvailabilityOccupancyTests(TestCase):
    fixtures = ["availability_demo"]

    def test_ac1_shows_only_unreserved_and_rejected_only_slots(self):
        with self.assertNumQueries(1):
            response = self.client.get(reverse("availability"), {"date": "2027-01-16"})
        self.assertContains(response, "09:00–10:00")
        self.assertContains(response, "10:00–11:00")
        self.assertNotContains(response, "11:00–12:00")
        self.assertNotContains(response, "12:00–13:00")
        self.assertNotContains(response, "当天无可预约器材")

    def test_rejection_does_not_override_an_occupying_reservation(self):
        rejected = Reservation.objects.get(status=ReservationStatus.REJECTED)
        Reservation.objects.create(slot=rejected.slot, student=rejected.student)
        response = self.client.get(reverse("availability"), {"date": "2027-01-16"})
        self.assertContains(response, "09:00–10:00")
        self.assertNotContains(response, "10:00–11:00")

    def test_ac2_reports_empty_when_all_slots_are_occupied_or_none_exist(self):
        for day in ("2027-01-17", "2027-01-18"):
            with self.subTest(day=day):
                response = self.client.get(reverse("availability"), {"date": day})
                self.assertContains(response, "当天无可预约器材")
                self.assertNotContains(response, "<section>")
