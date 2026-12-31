from django.contrib import admin
from django.urls import include, path

from core.nande_i18n import set_nande_language
from core.views import ecosystem_summary, healthz

urlpatterns = [
    path("i18n/language/", set_nande_language, name="nande-set-language"),
    path("healthz/", healthz, name="healthz"),
    path("ecosystem/summary/", ecosystem_summary, name="ecosystem-summary"),
    path("admin/", admin.site.urls),
    path("", include("dashboard.urls")),
    path("accounts/", include("accounts.urls")),
    path("goals/", include("goals.urls")),
    path("habits/", include("habits.urls")),
    path("reviews/", include("reviews.urls")),
    path("projects/", include("projects_overview.urls")),
]
