from datetime import datetime

from django import forms
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.db import transaction
from django.db.models import Exists, F, OuterRef
from django.utils import timezone
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST

from inventory.models import Equipment, Slot


class EquipmentNameForm(forms.Form):
    name = forms.CharField(label="器材名称", max_length=100)


class SlotForm(forms.Form):
    date = forms.DateField(label="日期", widget=forms.DateInput(attrs={"type": "date"}), required=False)
    start = forms.TimeField(label="开始时间", widget=forms.TimeInput(attrs={"type": "time"}), required=False)
    end = forms.TimeField(label="结束时间", widget=forms.TimeInput(attrs={"type": "time"}), required=False)
    optional = False

    def clean(self):
        data = super().clean()
        if self.errors:
            return data
        date, start, end = (data.get(key) for key in ("date", "start", "end"))
        if self.optional and all(value is None for value in (date, start, end)):
            return data
        if None in (date, start, end):
            raise forms.ValidationError("请同时填写日期、开始时间和结束时间。")
        if start >= end:
            raise forms.ValidationError("开始时间必须早于结束时间。")
        if datetime.combine(date, start) <= timezone.localtime().replace(tzinfo=None):
            raise forms.ValidationError("请选择尚未开始的时段。")
        return data

    def slot_fields(self):
        return {key: self.cleaned_data[key] for key in ("date", "start", "end")}


class EquipmentCreationForm(EquipmentNameForm, SlotForm):
    optional = True


def require_equipment_manager(user):
    if not (user.is_active and user.is_staff and user.has_perm("inventory.manage_equipment")):
        raise PermissionDenied


def render_equipment_list(request, form=None, error=None, status=200):
    return render(
        request,
        "inventory/equipment_management.html",
        {
            "equipment": Equipment.objects.annotate(
                has_slots=Exists(Slot.objects.filter(equipment_id=OuterRef("pk")))
            ).order_by("name", "pk"),
            "form": form if form is not None else EquipmentCreationForm(),
            "error": error,
        },
        status=status,
    )


@require_http_methods(["GET", "HEAD", "POST"])
@csrf_protect
def equipment_list(request):
    require_equipment_manager(request.user)
    if request.method == "POST":
        form = EquipmentCreationForm(request.POST)
        if not form.is_valid():
            return render_equipment_list(request, form=form, status=400)
        with transaction.atomic():
            item = Equipment.objects.create(name=form.cleaned_data["name"])
            if form.cleaned_data["date"] is not None:
                Slot.objects.create(equipment=item, **form.slot_fields())
        return redirect("manage-equipment")
    return render_equipment_list(request)


@require_POST
@csrf_protect
def update_equipment(request, equipment_id):
    require_equipment_manager(request.user)
    item = get_object_or_404(Equipment, pk=equipment_id)
    action = request.POST.get("action")
    if action == "rename":
        form = EquipmentNameForm(request.POST)
        if not form.is_valid():
            return render_equipment_list(request, error="请输入 1 至 100 个字符的器材名称。", status=400)
        changes = {"name": form.cleaned_data["name"]}
    elif action in ("disable", "restore"):
        changes = {"is_active": action == "restore"}
    else:
        return HttpResponse("无法识别的器材操作。", status=400)

    # Update only the selected field. A concurrent rename must not revert an enable/disable.
    Equipment.objects.filter(pk=item.pk).update(**changes)
    return redirect("manage-equipment")


@require_http_methods(["GET", "HEAD", "POST"])
@csrf_protect
def add_equipment_slot(request, equipment_id):
    require_equipment_manager(request.user)
    item = get_object_or_404(Equipment, pk=equipment_id)
    form = SlotForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        fields = form.slot_fields()
        with transaction.atomic():
            # Acquire the SQLite writer lock before checking overlaps.
            Equipment.objects.filter(pk=item.pk).update(is_active=F("is_active"))
            overlaps = Slot.objects.filter(
                equipment=item, date=fields["date"],
                start__lt=fields["end"], end__gt=fields["start"],
            ).exists()
            if overlaps:
                form.add_error(None, "该时段与此器材已有时段重叠。")
            else:
                Slot.objects.create(equipment=item, **fields)
                return redirect("manage-equipment")
    return render(
        request, "inventory/equipment_slot.html", {"item": item, "form": form},
        status=400 if request.method == "POST" else 200,
    )
