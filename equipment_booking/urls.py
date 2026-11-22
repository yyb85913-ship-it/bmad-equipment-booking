from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from inventory.views import availability, my_reservations, submit_reservation

urlpatterns = [
    path("login", LoginView.as_view(template_name="inventory/login.html"), name="login"),
    path("logout", LogoutView.as_view(next_page="login"), name="logout"),
    path("availability", availability, name="availability"),
    path("reservations", submit_reservation, name="submit-reservation"),
    path("my-reservations", my_reservations, name="my-reservations"),
]
