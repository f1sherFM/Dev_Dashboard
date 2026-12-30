from django.contrib import admin

from .models import Goal
from .services import _generate_unique_slug, apply_completion_timestamp, sync_existing_completion


@admin.register(Goal)
class GoalAdmin(admin.ModelAdmin):
    list_display = ("title", "type", "status", "priority", "deadline", "is_archived")
    list_filter = ("type", "status", "priority", "is_archived")
    search_fields = ("title", "slug", "description")
    readonly_fields = ("slug", "created_at", "updated_at", "completed_at")


    def save_model(self, request, obj, form, change):
        if not change:
            obj.slug = _generate_unique_slug(obj.title)
            apply_completion_timestamp(obj)
        else:
            sync_existing_completion(obj)
        super().save_model(request, obj, form, change)
