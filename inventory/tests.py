from datetime import date, datetime, time, timedelta, timezone
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.test import TestCase

from inventory.models import Equipment, Slot


class SeedInventoryTests(TestCase):
    def test_ac1_seed_has_100_equipment_with_linked_slots_and_is_repeatable(self):
        call_command("seed_inventory")
        call_command("seed_inventory")
        self.assertEqual(Equipment.objects.count(), 100)
        self.assertEqual(Slot.objects.count(), 100)
        self.assertEqual(Slot.objects.select_related("equipment").count(), 100)
        self.assertEqual(
            {slot.equipment.pk for slot in Slot.objects.select_related("equipment")},
            set(Equipment.objects.values_list("pk", flat=True)),
        )

    def test_ac2_invalid_or_overlapping_seed_leaves_database_empty(self):
        start = datetime(2027, 1, 15, 1, tzinfo=timezone.utc)
        hour = timedelta(hours=1)
        good = (1, start, start + hour)
        invalid = [
            (2, start, start),
            (2, start, start - hour),
            (1, start + hour / 2, start + hour * 2),
        ]
        for other in invalid:
            with self.subTest(slot=other):
                with patch(
                    "inventory.management.commands.seed_inventory.seed_slots",
                    return_value=[good, other],
                ):
                    with self.assertRaises(CommandError):
                        call_command("seed_inventory")
                self.assertFalse(Slot.objects.exists())
                self.assertFalse(Equipment.objects.exists())

    def test_ac3_local_date_and_database_index(self):
        start = datetime(2027, 1, 14, 17, tzinfo=timezone.utc)
        with patch(
            "inventory.management.commands.seed_inventory.seed_slots",
            return_value=[(1, start, start + timedelta(hours=1))],
        ):
            call_command("seed_inventory")
        slot = Slot.objects.get()
        self.assertEqual(slot.date, date(2027, 1, 15))
        self.assertEqual(slot.start, time(1))
        with connection.cursor() as cursor:
            constraints = connection.introspection.get_constraints(
                cursor, Slot._meta.db_table
            )
        self.assertTrue(
            any(
                item["index"] and item["columns"] == ["date"]
                for item in constraints.values()
            )
        )
