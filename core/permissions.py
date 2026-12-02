"""Role helpers and view decorators."""
from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from .models import UserProfile


def is_admin(user):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    profile = getattr(user, 'profile', None)
    return bool(profile and profile.role == UserProfile.Role.ADMIN)


def admin_required(view_func):
    """Allow only admins; employees are sent back to their dashboard with a notice."""

    @login_required
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not is_admin(request.user):
            messages.error(request, 'That area is for administrators only.')
            return redirect('dashboard')
        return view_func(request, *args, **kwargs)

    return wrapper
