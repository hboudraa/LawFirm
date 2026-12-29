from django.urls import path

from . import views, views_extra

app_name = "core"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("search/", views_extra.SearchView.as_view(), name="search"),
    path("archive/", views_extra.ArchiveView.as_view(), name="archive"),
    path("settings/", views.SettingsHubView.as_view(), name="settings"),
    path("settings/lookups/<slug:key>/", views.LookupListView.as_view(), name="lookup_list"),
    path("settings/lookups/<slug:key>/new/", views.LookupFormView.as_view(), name="lookup_create"),
    path("settings/lookups/<slug:key>/<uuid:pk>/edit/", views.LookupFormView.as_view(), name="lookup_edit"),
    path("settings/lookups/<slug:key>/<uuid:pk>/toggle/", views.LookupToggleView.as_view(), name="lookup_toggle"),
]
