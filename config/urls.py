from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("clients/", include("apps.clients.urls")),
    path("cases/", include("apps.cases.urls")),
    path("hearings/", include("apps.hearings.urls")),
    path("documents/", include("apps.documents.urls")),
    path("finance/", include("apps.finance.urls")),
    path("tasks/", include("apps.tasks.urls")),
    path("reports/", include("apps.reports.urls")),
    path("backups/", include("apps.backups.urls")),
    path("", include("apps.security.urls")),
    path("audit/", include("apps.audit.urls")),
    path("", include("apps.accounts.urls")),
    path("", include("apps.lawyers.urls")),
    path("", include("apps.core.urls")),
]

if settings.ENABLE_ADMIN:
    urlpatterns.insert(0, path("admin/", admin.site.urls))
