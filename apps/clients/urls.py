from django.urls import path

from . import views

app_name = "clients"
urlpatterns = [
    path("", views.ClientListView.as_view(), name="list"),
    path("new/", views.ClientCreateView.as_view(), name="create"),
    path("geo/wilaya/", views.WilayaDairasView.as_view(), name="geo_wilaya"),
    path("<uuid:pk>/", views.ClientDetailView.as_view(), name="detail"),
    path("<uuid:pk>/edit/", views.ClientUpdateView.as_view(), name="edit"),
    path("<uuid:pk>/archive/", views.ClientArchiveView.as_view(), name="archive"),
]
