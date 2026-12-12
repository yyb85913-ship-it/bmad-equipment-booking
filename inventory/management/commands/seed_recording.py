from datetime import time, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.timezone import localdate

from inventory.models import Equipment, Reservation, ReservationStatus, Slot, Student


DEMO_PASSWORD = "CampusDemo-2027!"
EQUIPMENT_SCHEDULE = {
    "索尼微单相机 A": (10, 14),
    "无线领夹麦克风套装": (9, 15),
    "便携投影仪": (11,),
    "摄影三脚架": (13,),
    "便携录音笔": (10,),
    "LED 补光灯": (14,),
    "手持云台稳定器": (10,),
    "无线翻页笔": (11,),
    "会议全向麦克风": (13,),
    "便携幕布": (15,),
}


class Command(BaseCommand):
    help = "Load the campus recording dataset into a freshly migrated local database."

    @transaction.atomic
    def handle(self, *args, **options):
        users = get_user_model().objects
        if users.exists() or Equipment.objects.exists():
            raise CommandError("录屏数据需要刚迁移的新 SQLite 文件。")

        day = localdate() + timedelta(days=1)
        student = Student.objects.create(
            user=users.create_user("campus-student", password=DEMO_PASSWORD),
            name="林晓",
            class_name="数媒 2401",
        )
        for username, model, codename in (
            ("campus-reviewer", "reservation", "review_reservation"),
            ("campus-equipment", "equipment", "manage_equipment"),
        ):
            account = users.create_user(username, password=DEMO_PASSWORD, is_staff=True)
            permission = Permission.objects.get(
                content_type__app_label="inventory", content_type__model=model, codename=codename
            )
            account.user_permissions.add(permission)
            if model == "reservation":
                reviewer = account

        slots = {}
        for name, hours in EQUIPMENT_SCHEDULE.items():
            equipment = Equipment.objects.create(name=name)
            for hour in hours:
                slots[name, hour] = Slot.objects.create(
                    equipment=equipment, date=day, start=time(hour), end=time(hour + 1)
                )

        for name, hour, status in (
            ("摄影三脚架", 13, ReservationStatus.PENDING),
            ("无线领夹麦克风套装", 9, ReservationStatus.APPROVED),
            ("便携投影仪", 11, ReservationStatus.REJECTED),
        ):
            reviewed = status != ReservationStatus.PENDING
            Reservation.objects.create(
                slot=slots[name, hour],
                student=student,
                status=status,
                reviewer=reviewer.get_username() if reviewed else "",
                reviewed_by=reviewer if reviewed else None,
            )
        self.stdout.write(self.style.SUCCESS(
            f"录屏日期 {day.isoformat()}，{len(EQUIPMENT_SCHEDULE)} 件器材、"
            f"{len(slots)} 个时段、3 条预置预约。"
        ))
        self.stdout.write("驳回重约：索尼微单相机 A 10:00–11:00")
        self.stdout.write("停用与恢复：无线领夹麦克风套装 15:00–16:00；本人已有 09:00–10:00 的通过记录。")
