"""Shared, bounded GET filters and pagination for HTML collection screens."""
from django.core.paginator import Paginator


def read_list_filters(request, choices):
    query = request.GET.get("q", "").strip()[:255]
    state = request.GET.get("state", "")
    if state not in {value for value, _ in choices}:
        state = ""
    return query, state


def list_page(request, *, queryset, query, state, choices, reset_url):
    page = Paginator(queryset, 30).get_page(request.GET.get("page"))
    return {
        "page_obj": page, "filter_query": query, "filter_state": state,
        "filter_choices": choices, "is_filtered": bool(query or state),
        "reset_url": reset_url,
    }
