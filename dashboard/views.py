from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.views.decorators.cache import never_cache

from core.report_dates import report_date

from .presentation import localized_service_panel
from .selectors import get_dashboard_context, get_ecosystem_service_panel, get_weekly_summary

@never_cache
def home(request):
    if request.user.is_authenticated:
        context = get_dashboard_context()
    else:
        context = {"ecosystem_service_panel": get_ecosystem_service_panel(include_summaries=False)}
    context["ecosystem_service_panel"] = localized_service_panel(context["ecosystem_service_panel"])
    return render(request, "dashboard/home.html", context)


@login_required
def weekly_summary_view(request):
    reference_date = report_date(request.GET.get("date"))
    context = get_weekly_summary(reference_date=reference_date)
    return render(request, "dashboard/weekly_summary.html", context)
