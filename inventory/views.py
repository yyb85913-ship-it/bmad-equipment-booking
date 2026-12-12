from sqlite3 import SQLITE_BUSY, SQLITE_CONSTRAINT_UNIQUE

from django import forms
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Exists, F, OuterRef
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST, require_safe

from inventory.models import Equipment, OCCUPYING_STATUSES, Reservation, ReservationStatus
from inventory.eligibility import eligible_slots
from inventory.submission import ReservationSubmissionForm, student_from_session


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
            eligible_slots().filter(date=form.cleaned_data["date"])
            .filter(~Exists(occupying))
            .select_related("equipment")
            .order_by("equipment__name", "equipment_id", "start", "end")
        )
    return render(request, "inventory/availability.html", {"form": form, "slots": slots})


@require_safe
def my_reservations(request):
    student = student_from_session(request)
    reservations = (
        Reservation.objects.filter(student=student)
        .select_related("slot__equipment", "student")
        .order_by("-submitted_at", "-pk")
    )
    status = request.GET.get("status", "")
    invalid_status = bool(status) and status not in ReservationStatus.values
    if invalid_status:
        status = ""
    if status:
        reservations = reservations.filter(status=status)
    return render(
        request,
        "inventory/my_reservations.html",
        {
            "reservations": reservations,
            "status_choices": ReservationStatus.choices,
            "selected_status": status,
            "invalid_status": invalid_status,
        },
    )


@require_POST
def submit_reservation(request):
    student = student_from_session(request)
    form = ReservationSubmissionForm(request.POST)
    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=400)

    slot = form.cleaned_data["slot_id"]
    try:
        with transaction.atomic():
            # Take the SQLite writer lock before re-reading eligibility.
            # Management changes take the same writer lock and cannot interleave.
            Equipment.objects.filter(pk=slot.equipment_id).update(is_active=F("is_active"))
            if not eligible_slots().filter(pk=slot.pk).exists():
                return JsonResponse({"error": "该时段当前不可预约，请重新查询"}, status=409)
            Reservation.objects.create(student=student, slot=slot)
    except IntegrityError as error:
        # The reservation table's only application-level unique constraint is on occupancy.
        if getattr(error.__cause__, "sqlite_errorcode", None) != SQLITE_CONSTRAINT_UNIQUE:
            raise
        return reservation_failure(request, slot, status=409, message="时段已被占用，请刷新后重选")

    except OperationalError as error:
        if getattr(error.__cause__, "sqlite_errorcode", None) != SQLITE_BUSY:
            raise
        return reservation_failure(request, slot, status=503, message="请重试")

    return redirect("my-reservations")


def reservation_failure(request, slot, *, status, message):
    if request.get_preferred_type(["application/json", "text/html"]) != "text/html":
        return JsonResponse({"error": message}, status=status)

    return render(
        request,
        "inventory/reservation_failure.html",
        {
            "message": "本次未创建预约" if status == 503 else "时段已被占用",
            "return_label": "返回当天重新查询" if status == 503 else "返回当天重选",
            "return_url": reverse("availability", query={"date": slot.date.isoformat()}),
        },
        status=status,
    )
