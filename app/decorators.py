from functools import wraps

from flask import flash, redirect, session, url_for


def role_required(role):
    """Require an active session with the given role."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if "user_id" not in session:
                flash("Please log in to access this page.", "warning")
                return redirect(url_for("auth.login"))

            if session.get("role") != role:
                flash("You do not have access to that page.", "danger")
                return redirect(url_for("auth.index"))

            return view_func(*args, **kwargs)

        return wrapped

    return decorator
