from django.db.models import Q
from django.utils.timezone import localtime

from inventory.models import Slot


def eligible_slots():
    now = localtime()
    future = Q(date__gt=now.date()) | Q(date=now.date(), start__gt=now.time())
    return Slot.objects.filter(future, equipment__is_active=True)
