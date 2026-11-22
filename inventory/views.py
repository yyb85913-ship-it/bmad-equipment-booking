from sqlite3 import SQLITE_BUSY, SQLITE_CONSTRAINT_UNIQUE

from django import forms
from django.db import IntegrityError, OperationalError, transaction
from django.db.models import Exists, OuterRef
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST, require_safe

from inventory.models import OCCUPYING_STATUSES, Reservation, ReservationStatus, Slot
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
            Slot.objects.filter(date=form.cleaned_data["date"])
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

    try:
        with transaction.atomic():
            Reservation.objects.create(student=student, slot=form.cleaned_data["slot_id"])
    except IntegrityError as error:
        # The reservation table's only application-level unique constraint is on occupancy.
        if getattr(error.__cause__, "sqlite_errorcode", None) != SQLITE_CONSTRAINT_UNIQUE:
            raise
        return JsonResponse({"error": "时段已被占用，请刷新后重选"}, status=409)

    except OperationalError as error:
        if getattr(error.__cause__, "sqlite_errorcode", None) != SQLITE_BUSY:
            raise
        return JsonResponse({"error": "请重试"}, status=503)

    return redirect("my-reservations")
