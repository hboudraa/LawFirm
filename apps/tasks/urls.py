from django.urls import path

from . import views

app_name = "tasks"
urlpatterns = [
    path("", views.TaskListView.as_view(), name="list"),
    path("new/", views.TaskCreateView.as_view(), name="create"),
    path("<uuid:pk>/edit/", views.TaskUpdateView.as_view(), name="edit"),
    path("<uuid:pk>/archive/", views.TaskArchiveView.as_view(), name="archive"),
    path("<uuid:pk>/<slug:action>/", views.TaskStatusView.as_view(), name="status"),
]
