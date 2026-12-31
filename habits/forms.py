from django import forms
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

from .models import Habit, HabitEntry


class HabitForm(forms.ModelForm):
    class Meta:
        model = Habit
        fields = ("name", "description", "frequency", "target_count", "unit", "is_active")
        labels = {
            "name": _("Name"),
            "description": _("Description"),
            "frequency": _("Frequency"),
            "target_count": _("Target count"),
            "unit": _("Unit"),
            "is_active": _("Active"),
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }


class HabitEntryForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["date"].initial = self.initial.get("date") or timezone.localdate()

    class Meta:
        model = HabitEntry
        fields = ("date", "value", "note")
        labels = {
            "date": _("Date"),
            "value": _("Value"),
            "note": _("Note"),
        }
        widgets = {
            "date": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "note": forms.Textarea(attrs={"rows": 3}),
        }
