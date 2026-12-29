from django.urls import path

from . import views

app_name = "cases"
urlpatterns = [
    path("", views.CaseFileListView.as_view(), name="list"),
    path("new/", views.CaseFileCreateView.as_view(), name="create"),
    path("<uuid:pk>/", views.CaseFileDetailView.as_view(), name="detail"),
    path("<uuid:pk>/edit/", views.CaseFileUpdateView.as_view(), name="edit"),
    path("<uuid:pk>/archive/", views.CaseFileArchiveView.as_view(), name="archive"),
    path("<uuid:file_pk>/legal-cases/new/", views.LegalCaseCreateView.as_view(), name="legalcase_create"),
    path("legal-cases/<uuid:pk>/", views.LegalCaseDetailView.as_view(), name="legalcase_detail"),
    path("legal-cases/<uuid:case_pk>/events/new/", views.CaseEventCreateView.as_view(), name="event_create"),
    path("legal-cases/<uuid:case_pk>/judgments/new/", views.JudgmentCreateView.as_view(), name="judgment_create"),
    path("judgments/<uuid:pk>/edit/", views.JudgmentUpdateView.as_view(), name="judgment_edit"),
    path("judgments/<uuid:pk>/file/", views.JudgmentFileView.as_view(), name="judgment_file"),
    path("legal-cases/<uuid:pk>/edit/", views.LegalCaseUpdateView.as_view(), name="legalcase_edit"),
    path("legal-cases/<uuid:pk>/archive/", views.LegalCaseArchiveView.as_view(), name="legalcase_archive"),
    path("legal-cases/<uuid:case_pk>/parties/new/", views.CasePartyCreateView.as_view(), name="party_create"),
    path("parties/<uuid:pk>/edit/", views.CasePartyUpdateView.as_view(), name="party_edit"),
    path("parties/<uuid:pk>/archive/", views.CasePartyArchiveView.as_view(), name="party_archive"),
]
