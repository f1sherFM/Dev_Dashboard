from django.urls import path, register_converter
from django.urls.converters import SlugConverter
from django.utils.text import slugify


def allocate_slug(model, value, fallback):
    """Provide a usable unique route; called by service and admin writes."""
    base = slugify(value) or fallback
    max_length = model._meta.get_field("slug").max_length
    index = 1
    while True:
        suffix = "" if index == 1 else f"-{index}"
        slug = f"{base[:max_length - len(suffix)]}{suffix}"
        if slug != "create" and not model.objects.filter(slug=slug).exists():
            return slug
        index += 1


class DetailSlugConverter(SlugConverter):
    def to_url(self, value):
        if value == "create":
            raise ValueError("The create route is reserved.")
        return super().to_url(value)


class ReservedSlugConverter(SlugConverter):
    regex = "create"


register_converter(DetailSlugConverter, "dashboard_detail_slug")
register_converter(ReservedSlugConverter, "dashboard_reserved_slug")


def detail_routes(view):
    # Reversing with the shadowed legacy slug falls back to this dedicated
    # detail URL. Both its identity and existing edit/log URLs remain stable.
    return [
        path("detail/<dashboard_reserved_slug:slug>/", view, name="detail"),
        path("<dashboard_detail_slug:slug>/", view, name="detail"),
    ]
