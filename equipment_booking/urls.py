from django.urls import path

from inventory.views import availability, my_reservations

urlpatterns = [
    path("availability", availability, name="availability"),
    path("my-reservations", my_reservations, name="my-reservations"),
]
