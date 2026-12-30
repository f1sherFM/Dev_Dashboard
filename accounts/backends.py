from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class OwnerBackend(ModelBackend):
    """The MVP has one shared workspace, so authentication must be owner-only."""

    def user_can_authenticate(self, user):
        if not super().user_can_authenticate(user):
            return False
        configured_owner = settings.NANDE_OWNER_USERNAME
        if configured_owner:
            return user.get_username() == configured_owner
        active_ids = list(
            get_user_model()._default_manager.filter(is_active=True)
            .order_by("pk")
            .values_list("pk", flat=True)[:2]
        )
        return active_ids == [user.pk]
