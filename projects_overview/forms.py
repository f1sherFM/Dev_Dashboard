from django import forms
from django.utils.translation import gettext_lazy as _

from .models import ProjectSnapshot


class ProjectSnapshotForm(forms.ModelForm):
    class Meta:
        model = ProjectSnapshot
        fields = (
            "name",
            "description",
            "status",
            "current_focus",
            "next_step",
            "repo_url",
            "demo_url",
            "started_at",
            "last_updated",
            "is_active",
        )
        labels = {
            "name": _("Name"),
            "description": _("Description"),
            "status": _("Status"),
            "current_focus": _("Current focus"),
            "next_step": _("Next step"),
            "repo_url": _("Repository URL"),
            "demo_url": _("Demo URL"),
            "started_at": _("Started at"),
            "last_updated": _("Last updated"),
            "is_active": _("Active"),
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "current_focus": forms.Textarea(attrs={"rows": 3}),
            "next_step": forms.Textarea(attrs={"rows": 3}),
            "started_at": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
            "last_updated": forms.DateInput(format="%Y-%m-%d", attrs={"type": "date"}),
        }
