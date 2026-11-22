from datetime import date, time

from django.test import TestCase
from django.urls import reverse

from inventory.models import Equipment, Slot


class AvailabilityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        equipment = Equipment.objects.create(name="Projector")
        other_equipment = Equipment.objects.create(name="Tripod")
        cls.date = date(2027, 1, 15)
        cls.next_date = date(2027, 1, 16)
        Slot.objects.create(
            equipment=equipment, date=cls.date, start=time(9), end=time(10)
        )
        Slot.objects.create(
            equipment=equipment, date=cls.date, start=time(10), end=time(11)
        )
        Slot.objects.create(
            equipment=other_equipment, date=cls.next_date, start=time(14), end=time(15)
        )

    def test_ac1_shows_start_and_end_for_selected_date_only(self):
        for selected, shown, hidden in (
            (self.date, "09:00–10:00", "14:00–15:00"),
            (self.next_date, "14:00–15:00", "09:00–10:00"),
        ):
            with self.subTest(selected=selected):
                response = self.client.get(reverse("availability"), {"date": selected})
                self.assertContains(response, shown)
                self.assertNotContains(response, hidden)

    def test_ac2_groups_slots_and_omits_equipment_without_slots(self):
        with self.assertNumQueries(1):
            response = self.client.get(reverse("availability"), {"date": self.date})
        self.assertContains(
            response,
            "<section><h2>Projector</h2><ul>"
            "<li>09:00–10:00</li><li>10:00–11:00</li></ul></section>",
            html=True,
        )
        self.assertNotContains(response, "Tripod")

    def test_invalid_date_renders_form_error(self):
        response = self.client.get(reverse("availability"), {"date": "2027-02-30"})
        self.assertTrue(response.context["form"].errors["date"])
        self.assertNotContains(response, "Projector")
