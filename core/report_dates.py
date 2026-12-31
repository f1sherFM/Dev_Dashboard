"""Strict ISO dates and representable Monday–Sunday reporting windows."""
from datetime import date, timedelta

from django.http import Http404
from django.utils import timezone
from django.utils.translation import gettext as _


FIRST_WEEK = date.min  # Monday
LAST_WEEK = date.max - timedelta(days=date.max.weekday() + 7)


def iso_date(raw):
    try:
        value = date.fromisoformat(raw)
    except ValueError:
        raise Http404(_("Expected a date in YYYY-MM-DD format.")) from None
    if value.isoformat() != raw:
        raise Http404(_("Expected a date in YYYY-MM-DD format."))
    return value


def report_date(raw):
    value = iso_date(raw) if raw is not None else timezone.localdate()
    if value > LAST_WEEK + timedelta(days=6):
        raise Http404(_("No complete reporting week contains this date."))
    return value
