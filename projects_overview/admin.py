from django.contrib import admin

from .models import ProjectSnapshot
from .services import _generate_unique_slug


@admin.register(ProjectSnapshot)
class ProjectSnapshotAdmin(admin.ModelAdmin):
    list_display = ("name", "status", "is_active", "started_at", "last_updated")
    list_filter = ("status", "is_active")
    search_fields = ("name", "slug", "description", "current_focus", "next_step")
    readonly_fields = ("slug", "created_at", "updated_at")


    def save_model(self, request, obj, form, change):
        if not change:
            obj.slug = _generate_unique_slug(obj.name)
        super().save_model(request, obj, form, change)
