from django.db import transaction
from django.utils import timezone

from core.slugs import allocate_slug

from .models import Goal, GoalStatus


def _generate_unique_slug(value):
    return allocate_slug(Goal, value, "goal")


def apply_completion_timestamp(goal, *, previous_status=None):
    if goal.status != GoalStatus.COMPLETED:
        goal.completed_at = None
    elif previous_status != GoalStatus.COMPLETED:
        goal.completed_at = timezone.now()


def sync_existing_completion(goal):
    # ModelForm validation may already have changed the instance's status.
    # Inspect the persisted state under the surrounding write transaction.
    previous = Goal.objects.select_for_update().values("status", "completed_at").get(pk=goal.pk)
    goal.completed_at = previous["completed_at"]
    apply_completion_timestamp(goal, previous_status=previous["status"])


@transaction.atomic
def create_goal(*, title, description="", type, status, priority, deadline=None, is_archived=False):
    completed_at = timezone.now() if status == GoalStatus.COMPLETED else None
    goal = Goal(
        title=title,
        slug=_generate_unique_slug(title),
        description=description,
        type=type,
        status=status,
        priority=priority,
        deadline=deadline,
        completed_at=completed_at,
        is_archived=is_archived,
    )
    goal.full_clean()
    goal.save()
    return goal


@transaction.atomic
def update_goal(*, goal, title, description="", type, status, priority, deadline=None, is_archived=False):
    goal.title = title
    goal.description = description
    goal.type = type
    goal.status = status
    goal.priority = priority
    goal.deadline = deadline
    goal.is_archived = is_archived

    sync_existing_completion(goal)

    goal.full_clean()
    goal.save()
    return goal
