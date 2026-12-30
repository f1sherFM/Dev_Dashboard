from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.urls import reverse


class OwnerAdmissionTests(TestCase):
    @override_settings(NANDE_OWNER_USERNAME="")
    def test_public_signup_is_closed_on_empty_and_populated_installations(self):
        for existing_owner in (False, True):
            if existing_owner:
                User.objects.create_user(username="owner")
            response = self.client.post(reverse("accounts:signup"), {
                "username": "candidate", "password1": "synthetic-password-123!",
                "password2": "synthetic-password-123!",
            })
            self.assertEqual(response.status_code, 403)
            self.assertEqual(User.objects.count(), int(existing_owner))

    @override_settings(NANDE_OWNER_USERNAME="")
    def test_sole_active_user_can_login_but_ambiguous_installation_fails_closed(self):
        user = User.objects.create_user(username="owner", password="synthetic-passphrase")
        self.assertTrue(self.client.login(username=user.username, password="synthetic-passphrase"))
        self.assertEqual(self.client.get(reverse("goals:list")).status_code, 200)
        # Existing sessions must reflect the current owner boundary.
        other = User.objects.create_user(username="other", password="another-passphrase")
        self.assertEqual(self.client.get(reverse("goals:list")).status_code, 302)
        self.assertFalse(self.client.login(username="owner", password="synthetic-passphrase"))
        self.assertFalse(self.client.login(username="other", password="another-passphrase"))
        other.is_active = False
        other.save()
        self.assertTrue(self.client.login(username="owner", password="synthetic-passphrase"))

    @override_settings(NANDE_OWNER_USERNAME="owner")
    def test_explicit_owner_controls_browser_and_admin_authentication(self):
        owner = User.objects.create_superuser(username="owner", password="synthetic-passphrase")
        other = User.objects.create_superuser(username="other", password="another-passphrase")
        self.assertFalse(self.client.login(username=other.username, password="another-passphrase"))
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("goals:list")).status_code, 302)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 302)
        self.assertTrue(self.client.login(username=owner.username, password="synthetic-passphrase"))
        self.assertEqual(self.client.get(reverse("goals:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("admin:index")).status_code, 200)
