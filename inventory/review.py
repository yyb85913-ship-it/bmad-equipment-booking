from sqlite3 import SQLITE_BUSY

from django.core.exceptions import PermissionDenied
from django.db import OperationalError, transaction
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.http import require_POST, require_safe

from inventory.models import Reservation, ReservationStatus


def require_reviewer(user):
    if not (user.is_active and user.is_staff and user.has_perm("inventory.review_reservation")):
        raise PermissionDenied


@require_safe
def review_queue(request):
    require_reviewer(request.user)
    pending = (
        Reservation.objects.filter(status=ReservationStatus.PENDING)
        .select_related("student", "slot__equipment")
        .order_by("submitted_at", "pk")
    )
    return render(request, "inventory/review_queue.html", {"pending": pending})


@require_POST
@csrf_protect
def review_reservation(request, reservation_id):
    require_reviewer(request.user)
    result = request.POST.get("status")
    if result not in (ReservationStatus.APPROVED, ReservationStatus.REJECTED):
        return HttpResponse("请选择通过或驳回。", status=400)

    try:
        with transaction.atomic():
            updated = Reservation.objects.filter(
                pk=reservation_id, status=ReservationStatus.PENDING
            ).update(
                status=result,
                reviewer=request.user.get_username(),
                reviewed_by=request.user,
            )
    except OperationalError as error:
        if getattr(error.__cause__, "sqlite_errorcode", None) != SQLITE_BUSY:
            raise
        return render(
            request, "inventory/review_conflict.html",
            {"message": "审核暂未写入，请返回列表重新检查。"}, status=503,
        )

    if not updated:
        return render(
            request, "inventory/review_conflict.html",
            {"message": "预约已变更，请返回列表查看。"}, status=409,
        )
    return redirect("review-queue")
