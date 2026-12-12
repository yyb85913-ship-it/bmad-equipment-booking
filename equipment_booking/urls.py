from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from inventory.equipment_management import add_equipment_slot, equipment_list, update_equipment
from inventory.review import review_queue, review_reservation
from inventory.views import availability, my_reservations, submit_reservation

urlpatterns = [
    path("management/equipment", equipment_list, name="manage-equipment"),
    path("management/equipment/<int:equipment_id>", update_equipment, name="update-equipment"),
    path("management/equipment/<int:equipment_id>/slots/new", add_equipment_slot, name="add-equipment-slot"),
    path("management/reservations", review_queue, name="review-queue"),
    path(
        "management/reservations/<int:reservation_id>/review",
        review_reservation,
        name="review-reservation",
    ),
    path("login", LoginView.as_view(template_name="inventory/login.html"), name="login"),
    path("logout", LogoutView.as_view(next_page="login"), name="logout"),
    path("availability", availability, name="availability"),
    path("reservations", submit_reservation, name="submit-reservation"),
    path("my-reservations", my_reservations, name="my-reservations"),
]
