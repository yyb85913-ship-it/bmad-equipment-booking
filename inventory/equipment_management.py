from django import forms
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_http_methods, require_POST

from inventory.models import Equipment


class EquipmentNameForm(forms.Form):
    name = forms.CharField(label="器材名称", max_length=100)


def require_equipment_manager(user):
    if not (user.is_active and user.is_staff and user.has_perm("inventory.manage_equipment")):
        raise PermissionDenied


def render_equipment_list(request, form=None, error=None, status=200):
    return render(
        request,
        "inventory/equipment_management.html",
        {
            "equipment": Equipment.objects.order_by("name", "pk"),
            "form": form if form is not None else EquipmentNameForm(),
            "error": error,
        },
        status=status,
    )


@require_http_methods(["GET", "HEAD", "POST"])
@csrf_protect
def equipment_list(request):
    require_equipment_manager(request.user)
    if request.method == "POST":
        form = EquipmentNameForm(request.POST)
        if not form.is_valid():
            return render_equipment_list(request, form=form, status=400)
        Equipment.objects.create(name=form.cleaned_data["name"])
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
