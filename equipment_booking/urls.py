from django.urls import path

from inventory.views import availability, my_reservations, submit_reservation

urlpatterns = [
    path("availability", availability, name="availability"),
    path("reservations", submit_reservation, name="submit-reservation"),
    path("my-reservations", my_reservations, name="my-reservations"),
]
