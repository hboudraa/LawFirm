from django.urls import path

from . import views

app_name = "documents"
urlpatterns = [
    path("", views.DocumentListView.as_view(), name="list"),
    path("new/<uuid:file_pk>/", views.DocumentCreateView.as_view(), name="create"),
    path("<uuid:pk>/", views.DocumentDetailView.as_view(), name="detail"),
    path("<uuid:pk>/edit/", views.DocumentUpdateView.as_view(), name="edit"),
    path("<uuid:pk>/movement/", views.MovementCreateView.as_view(), name="movement"),
    path("<uuid:pk>/file/", views.DocumentFileView.as_view(), name="file"),
    path("<uuid:pk>/archive/", views.DocumentArchiveView.as_view(), name="archive"),
    path("receipts/<uuid:pk>/", views.ReceiptView.as_view(), name="receipt"),
]
