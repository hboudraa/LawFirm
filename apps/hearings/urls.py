from django.urls import path

from . import views

app_name = "hearings"
urlpatterns = [
    path("", views.HearingListView.as_view(), name="list"),
    path("new/", views.HearingCreateView.as_view(), name="create"),
    path("new/<uuid:case_pk>/", views.HearingCreateView.as_view(), name="create"),
    path("<uuid:pk>/edit/", views.HearingUpdateView.as_view(), name="edit"),
    path("<uuid:pk>/archive/", views.HearingArchiveView.as_view(), name="archive"),
]
