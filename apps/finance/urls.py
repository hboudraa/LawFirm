from django.urls import path

from . import views

app_name = "finance"
urlpatterns = [
    path("", views.AgreementListView.as_view(), name="agreements"),
    path("agreements/new/", views.AgreementCreateView.as_view(), name="agreement_create"),
    path("files/<uuid:file_pk>/clients/", views.FileClientsView.as_view(), name="file_clients"),
    path("new/<uuid:file_pk>/", views.AgreementCreateView.as_view(), name="agreement_create"),
    path("agreements/<uuid:pk>/", views.AgreementDetailView.as_view(), name="agreement"),
    path("agreements/<uuid:pk>/edit/", views.AgreementUpdateView.as_view(), name="agreement_edit"),
    path("agreements/<uuid:pk>/payments/new/", views.PaymentCreateView.as_view(), name="payment_create"),
    path("payments/<uuid:pk>/reverse/", views.PaymentReverseView.as_view(), name="payment_reverse"),
    path("payments/<uuid:pk>/receipt/", views.ReceiptView.as_view(), name="receipt"),
    path("expenses/", views.ExpenseListView.as_view(), name="expenses"),
    path("expenses/new/", views.ExpenseCreateView.as_view(), name="expense_create"),
    path("expenses/<uuid:pk>/void/", views.ExpenseVoidView.as_view(), name="expense_void"),
    path("report/", views.ReportView.as_view(), name="report"),
]
