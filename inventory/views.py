from django import forms
from django.db.models import Exists, OuterRef
from django.shortcuts import render
from django.views.decorators.http import require_safe

from inventory.models import OCCUPYING_STATUSES, Reservation, Slot


class AvailabilityForm(forms.Form):
    date = forms.DateField(
        label="日期",
        input_formats=["%Y-%m-%d"],
        widget=forms.DateInput(attrs={"type": "date"}),
        error_messages={"required": "请选择日期。", "invalid": "请输入有效日期。"},
    )


@require_safe
def availability(request):
    form = AvailabilityForm(request.GET or None)
    slots = ()
    if form.is_valid():
        occupying = Reservation.objects.filter(
            slot_id=OuterRef("pk"), status__in=OCCUPYING_STATUSES
        )
        slots = (
            Slot.objects.filter(date=form.cleaned_data["date"])
            .filter(~Exists(occupying))
            .select_related("equipment")
            .order_by("equipment__name", "equipment_id", "start", "end")
        )
    return render(request, "inventory/availability.html", {"form": form, "slots": slots})
