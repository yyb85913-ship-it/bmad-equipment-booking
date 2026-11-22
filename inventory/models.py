from django.db import models


class Equipment(models.Model):
    name = models.CharField(max_length=100)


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
