from django import forms
from django.core.exceptions import PermissionDenied

from inventory.models import Slot, Student


class ReservationSubmissionForm(forms.Form):
    slot_id = forms.ModelChoiceField(
        queryset=Slot.objects.all(),
        error_messages={
            "required": "请选择时段。",
            "invalid_choice": "请选择有效的时段。",
        },
    )


def student_from_session(request):
    user = request.user
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied
    try:
        return user.student
    except Student.DoesNotExist:
        raise PermissionDenied from None
