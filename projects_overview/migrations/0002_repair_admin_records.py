from django.db import migrations
from django.utils.text import slugify
import re


def repair(apps, schema_editor):
    model = apps.get_model("projects_overview", "ProjectSnapshot")
    records = model.objects.using(schema_editor.connection.alias)
    for row in records.order_by("pk").only("pk", "slug", "name").iterator():
        # Leave every existing syntactically valid route alone. Legacy admin
        # rows with blank/invalid slugs have no usable route.
        if re.fullmatch(r"[a-zA-Z0-9_-]+", row.slug):
            continue
        base = slugify(row.name) or "project"
        index = 1
        while True:
            suffix = "" if index == 1 else f"-{index}"
            candidate = f"{base[:255 - len(suffix)]}{suffix}"
            if candidate != "create" and not records.filter(slug=candidate).exists():
                records.filter(pk=row.pk).update(slug=candidate)
                break
            index += 1


class Migration(migrations.Migration):
    dependencies = [("projects_overview", "0001_initial")]
    operations = [migrations.RunPython(repair, migrations.RunPython.noop)]
