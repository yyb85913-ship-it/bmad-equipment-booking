from django.urls import path

from inventory.views import availability

urlpatterns = [path("availability", availability, name="availability")]
