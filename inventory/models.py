from django.conf import settings
from django.db import models


class Equipment(models.Model):
    name = models.CharField(max_length=100)
    is_active = models.BooleanField(default=True)

    class Meta:
        permissions = [("manage_equipment", "Can manage equipment")]


class Slot(models.Model):
    equipment = models.ForeignKey(Equipment, on_delete=models.PROTECT)
    date = models.DateField(db_index=True)
    start = models.TimeField()
    end = models.TimeField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(start__lt=models.F("end")),
                name="slot_start_before_end",
            )
        ]


class Student(models.Model):
    user = models.OneToOneField("auth.User", on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    class_name = models.CharField(max_length=100)


class ReservationStatus(models.TextChoices):
    PENDING = "pending", "待审核"
    APPROVED = "approved", "通过"
    REJECTED = "rejected", "驳回"


OCCUPYING_STATUSES = (ReservationStatus.PENDING, ReservationStatus.APPROVED)


class Reservation(models.Model):
    slot = models.ForeignKey(Slot, on_delete=models.PROTECT)
    student = models.ForeignKey(Student, on_delete=models.PROTECT)
    submitted_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=8, choices=ReservationStatus, default=ReservationStatus.PENDING
    )
    reviewer = models.CharField(max_length=150, blank=True, default="")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reviewed_reservations",
    )

    class Meta:
        permissions = [("review_reservation", "Can review reservations")]
        constraints = [
            models.UniqueConstraint(
                fields=["slot"],
                condition=models.Q(status__in=OCCUPYING_STATUSES),
                name="one_occupying_reservation_per_slot",
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(status=ReservationStatus.PENDING, reviewer="")
                    | (
                        models.Q(status__in=[ReservationStatus.APPROVED, ReservationStatus.REJECTED])
                        & ~models.Q(reviewer="")
                    )
                ),
                name="reservation_reviewer_matches_status",
            ),
        ]
        indexes = [models.Index(fields=["student", "submitted_at"])]
