from django import forms
from django.utils.translation import gettext_lazy as _

from .models import DailyReview, WeeklyReflection


class DailyReviewForm(forms.ModelForm):
    class Meta:
        model = DailyReview
        fields = (
            "date",
            "mood",
            "energy_level",
            "focus_score",
            "wins",
            "problems",
            "lessons",
            "tomorrow_plan",
            "overall_score",
        )
        labels = {
            "date": _("Date"),
            "mood": _("Mood"),
            "energy_level": _("Energy level"),
            "focus_score": _("Focus score"),
            "wins": _("Wins"),
            "problems": _("Problems"),
            "lessons": _("Lessons"),
            "tomorrow_plan": _("Tomorrow plan"),
            "overall_score": _("Overall score"),
        }
        widgets = {
            "date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "wins": forms.Textarea(attrs={"rows": 3}),
            "problems": forms.Textarea(attrs={"rows": 3}),
            "lessons": forms.Textarea(attrs={"rows": 3}),
            "tomorrow_plan": forms.Textarea(attrs={"rows": 3}),
        }


class WeeklyReflectionForm(forms.ModelForm):
    class Meta:
        model = WeeklyReflection
        fields = ("wins", "problems", "lessons", "next_week_focus")
        labels = {
            "wins": _("Wins"),
            "problems": _("Problems"),
            "lessons": _("Lessons"),
            "next_week_focus": _("Next week focus"),
        }
        widgets = {
            "wins": forms.Textarea(attrs={"rows": 3}),
            "problems": forms.Textarea(attrs={"rows": 3}),
            "lessons": forms.Textarea(attrs={"rows": 3}),
            "next_week_focus": forms.Textarea(attrs={"rows": 3}),
        }
