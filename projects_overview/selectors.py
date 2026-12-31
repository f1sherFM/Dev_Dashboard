from django.db.models import Q

from django.utils.translation import gettext_lazy as _

from .models import ProjectSnapshot


PROJECT_FILTERS = (("tracked", _("Tracked")), ("untracked", _("Not tracked")))


def get_projects_for_list(*, query="", state=""):
    projects = ProjectSnapshot.objects.all()
    if query:
        projects = projects.filter(Q(name__icontains=query) | Q(description__icontains=query)
                                   | Q(current_focus__icontains=query) | Q(next_step__icontains=query))
    if state in {"tracked", "untracked"}:
        projects = projects.filter(is_active=state == "tracked")
    return projects.order_by("-is_active", "name", "pk")


def get_active_projects():
    return ProjectSnapshot.objects.filter(is_active=True)


def get_project_by_slug(slug):
    return ProjectSnapshot.objects.filter(slug=slug)
