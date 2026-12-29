from django.urls import path

from . import views

app_name = "reports"
urlpatterns = [
    path("", views.ReportHubView.as_view(), name="hub"),
    path("<slug:slug>/<str:fmt>/", views.ReportDownloadView.as_view(), name="download"),
    path("<slug:slug>/<uuid:pk>/<str:fmt>/", views.ReportDownloadView.as_view(), name="download_obj"),
]
