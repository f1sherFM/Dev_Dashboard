from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from core.report_dates import iso_date, report_date

from .forms import DailyReviewForm, WeeklyReflectionForm
from .selectors import get_review_by_date, get_reviews_for_history, get_weekly_reflection
from .services import create_or_update_review, create_or_update_weekly_reflection


def _render_today_review_block(request, *, form, review, today, target, saved):
    return render(
        request,
        "reviews/partials/_today_review_block.html",
        {"form": form, "review": review, "today": today, "target": target, "saved": saved},
    )


@login_required
def today_review_view(request):
    today = timezone.localdate()
    # When a different date is submitted, edit that day's row instead of
    # binding its fields to today's review. An invalid date stays a form error.
    target = today
    if request.method == "POST":
        try:
            target = DailyReviewForm.base_fields["date"].clean(request.POST.get("date"))
        except ValidationError:
            pass
    review = get_review_by_date(target).first()
    form = DailyReviewForm(request.POST if request.method == "POST" else None, instance=review, initial={"date": today})
    saved = False
    if request.method == "POST" and form.is_valid():
        saved = True
        review = create_or_update_review(**form.cleaned_data)
        form = DailyReviewForm(instance=review)
    elif request.method == "POST" and review is not None:
        review.refresh_from_db()  # Bound ModelForms can mutate even on failed validation.

    if request.headers.get("HX-Request") == "true":
        return _render_today_review_block(request, form=form, review=review, today=today, target=target, saved=saved)

    return render(
        request,
        "reviews/today_review.html",
        {"form": form, "review": review, "today": today, "target": target, "saved": saved},
    )


@login_required
def review_history_view(request):
    return render(
        request,
        "reviews/review_history.html",
        {"reviews": get_reviews_for_history()},
    )


@login_required
def review_detail_view(request, review_date):
    review = get_object_or_404(get_review_by_date(iso_date(review_date)))
    return render(request, "reviews/review_detail.html", {"review": review})


@login_required
def weekly_reflection_view(request):
    reference_date = report_date(request.GET.get("date"))
    reflection = get_weekly_reflection(reference_date=reference_date)

    if request.method == "POST":
        form = WeeklyReflectionForm(request.POST, instance=reflection)
        if form.is_valid():
            reflection = create_or_update_weekly_reflection(
                reference_date=reference_date,
                wins=form.cleaned_data["wins"],
                problems=form.cleaned_data["problems"],
                lessons=form.cleaned_data["lessons"],
                next_week_focus=form.cleaned_data["next_week_focus"],
            )
            return redirect(f"{reverse('dashboard:weekly')}?date={reflection.week_start_date.isoformat()}")
    else:
        form = WeeklyReflectionForm(instance=reflection)

    return render(
        request,
        "reviews/weekly_reflection_form.html",
        {
            "form": form,
            "reflection": reflection,
            "reference_date": reference_date,
        },
    )
