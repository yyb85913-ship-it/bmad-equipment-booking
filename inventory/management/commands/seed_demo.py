from datetime import date, time, timedelta

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from inventory.models import Equipment, Reservation, ReservationStatus, Slot, Student


class Command(BaseCommand):
    help = "Load the local acceptance dataset into a freshly migrated database."

    @transaction.atomic
    def handle(self, *args, **options):
        users = get_user_model().objects
        if users.exists() or Equipment.objects.exists():
            raise CommandError("演示数据需要刚迁移的空数据库。")

        call_command("seed_inventory")
        students = [
            Student.objects.create(
                user=users.create_user(username=username, password="LocalDemo-2027!"),
                name=name,
                class_name=class_name,
            )
            for username, name, class_name in (
                ("student-a", "学生甲", "甲班"),
                ("student-b", "学生乙", "乙班"),
            )
        ]
        equipment = list(Equipment.objects.order_by("pk"))
        statuses = list(ReservationStatus)
        slots = Slot.objects.bulk_create([
            Slot(
                equipment=item,
                date=date(2027, 1, 1) + timedelta(days=offset),
                start=time(9),
                end=time(10),
            )
            for offset in range(10)
            for item in equipment
        ])
        Reservation.objects.bulk_create([
            Reservation(
                slot=slot,
                student=students[index % len(students)],
                status=statuses[index % len(statuses)],
                reviewer="" if statuses[index % len(statuses)] == ReservationStatus.PENDING
                else "演示审核人",
            )
            for index, slot in enumerate(slots)
        ])
        self.stdout.write(self.style.SUCCESS(
            f"Loaded {len(equipment)} equipment, {len(slots)} reservations, "
            f"and {len(students)} demo students."
        ))
