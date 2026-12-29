from django.urls import path

from . import views

app_name = "lawyers"
urlpatterns = [
    path("settings/office/", views.OfficeSettingsView.as_view(), name="office"),
    path("settings/lawyer/", views.LawyerProfileView.as_view(), name="lawyer"),
    path("files/office-logo/", views.LogoView.as_view(), name="logo"),
    path("files/lawyer-photo/", views.PhotoView.as_view(), name="photo"),
]
