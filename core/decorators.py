from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            user = request.user
            if not getattr(user, "is_authenticated", False):
                return redirect_to_login(request.get_full_path())

            if getattr(user, "is_superuser", False) or getattr(user, "role", "") == "admin":
                return view_func(request, *args, **kwargs)

            if getattr(user, "role", "") in roles:
                return view_func(request, *args, **kwargs)

            # Keep authenticated users inside the site instead of bouncing them to login.
            return redirect("core:home")

        return _wrapped

    return decorator
