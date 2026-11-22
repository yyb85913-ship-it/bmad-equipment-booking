from datetime import datetime, timedelta, timezone

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.timezone import localtime

from inventory.models import Equipment, Slot


def seed_slots():
    start = datetime(2027, 1, 15, 1, tzinfo=timezone.utc)
    for equipment_id in range(1, 101):
        yield equipment_id, start, start + timedelta(hours=1)


class Command(BaseCommand):
    help = "Load the fixed equipment and slot dataset."

    @transaction.atomic
    def handle(self, *args, **options):
        equipment_ids = range(1, 101)
        candidates = []
        for equipment_id, start, end in seed_slots():
            start_local, end_local = localtime(start), localtime(end)
            if (
                equipment_id not in equipment_ids
                or start_local.date() != end_local.date()
                or start_local.time() >= end_local.time()
            ):
                raise CommandError("Invalid equipment or slot time range.")
            candidates.append(
                (equipment_id, start_local.date(), start_local.time(), end_local.time())
            )

        previous = None
        for slot in sorted(candidates):
            if previous and slot[:2] == previous[:2] and slot[2] < previous[3]:
                raise CommandError("Overlapping slots in seed data.")
            previous = slot

        for equipment_id in equipment_ids:
            Equipment.objects.get_or_create(
                pk=equipment_id, defaults={"name": f"Equipment {equipment_id:03}"}
            )
        for equipment_id, date, start, end in candidates:
            same_day = Slot.objects.filter(equipment_id=equipment_id, date=date)
            exact = same_day.filter(start=start, end=end)
            if same_day.filter(start__lt=end, end__gt=start).exclude(
                start=start, end=end
            ).exists():
                raise CommandError("Seed slot overlaps an existing slot.")
            if not exact.exists():
                Slot.objects.create(
                    equipment_id=equipment_id, date=date, start=start, end=end
                )
