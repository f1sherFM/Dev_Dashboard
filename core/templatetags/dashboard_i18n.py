"""Presentation-only localization for the built-in default habit unit."""

from django import template
from django.utils.translation import gettext as _

register = template.Library()


@register.filter
def display_unit(unit):
    # Existing custom units are user content. Only the documented built-in
    # default "times" receives a localized display label.
    return _("times") if unit == "times" else unit
