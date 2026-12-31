from django.urls import path

from . import views

app_name = "backups"
urlpatterns = [
    path("", views.BackupListView.as_view(), name="list"),
    path("create/", views.BackupCreateView.as_view(), name="create"),
    path("<uuid:pk>/verify/", views.BackupVerifyView.as_view(), name="verify"),
    path("<uuid:pk>/download/", views.BackupDownloadView.as_view(), name="download"),
]
