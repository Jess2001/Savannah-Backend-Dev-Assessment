from django.urls import path
from doctors.views import DoctorListView


urlpatterns = [
    path("doctors", DoctorListView.as_view(), name="doctor-list"),
]
