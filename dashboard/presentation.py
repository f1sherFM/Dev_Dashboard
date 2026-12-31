"""Translate known summary presentation fields without changing wire contracts."""

import re
from urllib.parse import urlsplit

from django.utils.translation import gettext as _, gettext_noop, ngettext

from core.nande_i18n import url_with_language

# Summary APIs retain canonical English metadata; the receiving UI translates
# only documented labels. Recent item titles and arbitrary upstream labels
# are data, not translation identifiers.
_SERVICE_LABELS = {
    "dev_dashboard": gettext_noop("Home"),
    "knowledge_system": gettext_noop("Knowledge"),
    "knowledge_base": gettext_noop("Base"),
    "team_task_manager": gettext_noop("Tasks"),
}
_META = {
    gettext_noop("Command center"),
    gettext_noop("Daily execution, goals, habits, reviews, and project direction."),
    gettext_noop("Thinking workspace"),
    gettext_noop("Structured notes, search, and knowledge workflows."),
    gettext_noop("Personal library"),
    gettext_noop("Long-lived reference materials, notes, favorites, and profiles."),
    gettext_noop("Execution layer"),
    gettext_noop("Workspaces, projects, tasks, collaboration, and API surface."),
}
_STATUS = {
    gettext_noop("Offline"),
    gettext_noop("Not configured"),
    gettext_noop("Online"),
    gettext_noop("Degraded"),
    gettext_noop("HTTP error"),
    gettext_noop("Invalid response"),
    gettext_noop("Unavailable"),
    gettext_noop("Loaded"),
    gettext_noop("Authorization required"),
    gettext_noop("Invalid or unavailable response"),
    gettext_noop("Sign in required"),
}
_LABELS = {
    "dev_dashboard": {
        gettext_noop("Active goals"), gettext_noop("Active habits"),
        gettext_noop("Habits logged today"), gettext_noop("Active projects"),
        gettext_noop("Review today"), gettext_noop("Weekly summary"),
        gettext_noop("Goals"), gettext_noop("Projects"),
    },
    "knowledge_system": {
        gettext_noop("Notes"), gettext_noop("Hub notes"), gettext_noop("Pinned"),
        gettext_noop("Tags"), gettext_noop("Note links"), gettext_noop("Search"),
        gettext_noop("Hubs"),
    },
    "knowledge_base": {
        gettext_noop("Public notes"), gettext_noop("Total notes"), gettext_noop("Tags"),
        gettext_noop("Favorites"), gettext_noop("Comments"), gettext_noop("Notes"),
    },
    "team_task_manager": {
        gettext_noop("Workspaces"), gettext_noop("Active projects"), gettext_noop("Open tasks"),
        gettext_noop("Overdue tasks"), gettext_noop("High priority"), gettext_noop("Open invites"),
        gettext_noop("API docs"),
    },
}
_PRIORITIES = {gettext_noop("Low"), gettext_noop("Medium"), gettext_noop("High")}
_TASK_STATUSES = {gettext_noop("To do"), gettext_noop("In progress"), gettext_noop("Done")}
_NOTE_TYPES = {gettext_noop("Standard"), gettext_noop("Hub")}


def _known(value, allowed):
    return _(value) if isinstance(value, str) and value in allowed else value


def _localized_url(url, public_base):
    # The selector has already removed off-service or non-web targets. Recheck
    # origin here defensively; no current request query or credentials copied.
    if not url:
        return url
    try:
        parts, base = urlsplit(url), urlsplit(public_base)
        if (
            parts.scheme in {"http", "https"} and parts.hostname
            and not parts.username and not parts.password
            and (parts.scheme, parts.netloc) == (base.scheme, base.netloc)
        ):
            return url_with_language(url)
    except ValueError:
        pass
    return ""


def _recent_detail(service, value):
    if not isinstance(value, str):
        return value
    if service == "dev_dashboard":
        if value == "Active project":
            return _("Active project")
        for priority in _PRIORITIES:
            if value == f"{priority} priority goal":
                return _("%(priority)s priority goal") % {"priority": _(priority)}
    if service == "knowledge_system":
        return _known(value, _NOTE_TYPES)
    if service == "knowledge_base":
        # Provider currently returns a canonical decimal count followed by views.
        match = re.fullmatch(r"([0-9]{1,15}) views", value)
        if match:
            count = int(match.group(1))
            return ngettext("%(count)d view", "%(count)d views", count) % {"count": count}
    if service == "team_task_manager":
        for status in _TASK_STATUSES:
            prefix = f"{status} in "
            if value.startswith(prefix):
                return _("%(status)s in %(project)s") % {"status": _(status), "project": value[len(prefix):]}
    return value


def _check(info):
    if info is None:
        return None
    return {
        **info,
        "label": _known(info.get("label"), _STATUS),
        "detail": _known(info.get("detail"), _STATUS),
    }


def localized_service_panel(panel):
    if panel is None:
        return None
    services = []
    for service in panel["services"]:
        service_id, url = service["id"], service["url"]
        labels = _LABELS.get(service_id, ())
        summary = _check(service["summary"])
        summary["metrics"] = [
            {
                **metric,
                "label": _known(metric["label"], labels),
                "value": (
                    _known(metric["value"], {gettext_noop("Done"), gettext_noop("Open")})
                    if service_id == "dev_dashboard" and metric["label"] == "Review today"
                    else metric["value"]
                ),
            }
            for metric in summary["metrics"]
        ]
        # Don't translate recent titles (they are user-owned content).
        summary["recent_items"] = [
            {
                **item, "detail": _recent_detail(service_id, item.get("detail", "")),
                "url": _localized_url(item.get("url", ""), url),
            }
            for item in summary["recent_items"]
        ]
        summary["links"] = [
            {
                **item, "label": _known(item["label"], labels),
                "url": _localized_url(item.get("url", ""), url),
            }
            for item in summary["links"]
        ]
        services.append({
            **service, "label": _(_SERVICE_LABELS[service_id]) if service_id in _SERVICE_LABELS else service["label"],
            "url": _localized_url(url, url),
            "role": _known(service["role"], _META),
            "description": _known(service["description"], _META),
            "live": _check(service["live"]), "ready": _check(service["ready"]),
            "summary": summary,
        })
    return {**panel, "services": services}
