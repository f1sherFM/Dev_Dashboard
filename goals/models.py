from django.core.exceptions import ValidationError
from django.db import models
from django.utils.translation import gettext_lazy as _


class GoalType(models.TextChoices):
    PERSONAL = "personal", _("Personal")
    CAREER = "career", _("Career")
    HEALTH = "health", _("Health")
    LEARNING = "learning", _("Learning")


class GoalStatus(models.TextChoices):
    ACTIVE = "active", _("Active")
    PAUSED = "paused", _("Paused")
    COMPLETED = "completed", _("Completed")


class GoalPriority(models.TextChoices):
    LOW = "low", _("Low")
    MEDIUM = "medium", _("Medium")
    HIGH = "high", _("High")


class Goal(models.Model):
    title = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    description = models.TextField(blank=True)
    type = models.CharField(max_length=20, choices=GoalType.choices)
    status = models.CharField(
        max_length=20,
        choices=GoalStatus.choices,
        default=GoalStatus.ACTIVE,
    )
    priority = models.CharField(
        max_length=20,
        choices=GoalPriority.choices,
        default=GoalPriority.MEDIUM,
    )
    deadline = models.DateField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(blank=True, null=True)
    is_archived = models.BooleanField(default=False)

    class Meta:
        ordering = ["is_archived", "deadline", "-created_at"]

    def __str__(self):
        return self.title

    def clean(self):
        if not self._state.adding:
            original = Goal.objects.filter(pk=self.pk).values_list("slug", flat=True).first()
            if original and original != self.slug:
                raise ValidationError({"slug": _("Slug cannot be changed after creation.")})
