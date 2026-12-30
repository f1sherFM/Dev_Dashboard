from django.db import migrations
from django.utils.text import slugify
import re


def repair(apps, schema_editor):
    model = apps.get_model("goals", "Goal")
    records = model.objects.using(schema_editor.connection.alias)
    for row in records.order_by("pk").only("pk", "slug", "title").iterator():
        # Leave every existing syntactically valid route alone. Legacy admin
        # rows with blank/invalid slugs have no usable route.
        if re.fullmatch(r"[a-zA-Z0-9_-]+", row.slug):
            continue
        base = slugify(row.title) or "goal"
        index = 1
        while True:
            suffix = "" if index == 1 else f"-{index}"
            candidate = f"{base[:255 - len(suffix)]}{suffix}"
            if candidate != "create" and not records.filter(slug=candidate).exists():
                records.filter(pk=row.pk).update(slug=candidate)
                break
            index += 1
    # A non-completed goal should not be counted as completed. There is
    # no reliable date for old completed rows whose timestamp is null.
    records.exclude(status="completed").exclude(completed_at=None).update(completed_at=None)


class Migration(migrations.Migration):
    dependencies = [("goals", "0001_initial")]
    operations = [migrations.RunPython(repair, migrations.RunPython.noop)]
