from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .selectors import get_profile_for_user


def signup_view(request):
    if request.user.is_authenticated:
        return redirect("accounts:profile")

    # Enrollment is an operator action; a public bootstrap race must never
    # create an account on a fresh single-owner installation.
    return render(request, "accounts/signup.html", status=403)


@login_required
def profile_view(request):
    profile = get_profile_for_user(request.user)
    return render(request, "accounts/profile.html", {"profile": profile})
