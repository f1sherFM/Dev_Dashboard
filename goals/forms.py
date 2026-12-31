from django import forms
from django.utils.translation import gettext_lazy as _

from .models import Goal


class GoalForm(forms.ModelForm):
    class Meta:
        model = Goal
        fields = ("title", "description", "type", "status", "priority", "deadline", "is_archived")
        labels = {
            "title": _("Title"),
            "description": _("Description"),
            "type": _("Type"),
            "status": _("Status"),
            "priority": _("Priority"),
            "deadline": _("Deadline"),
            "is_archived": _("Archived"),
        }
        widgets = {
            "deadline": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "description": forms.Textarea(attrs={"rows": 5}),
        }
