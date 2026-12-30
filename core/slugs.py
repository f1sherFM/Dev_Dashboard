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
