from flask import Blueprint, flash, redirect, render_template, session, url_for
from sqlalchemy.exc import IntegrityError

from app import db
from .decorators import role_required
from .forms import LoginForm, RegisterForm
from .models import Batch, Lecturer, Student, User

auth_bp = Blueprint("auth", __name__)


def _scalar(value):
    """Return a single profile object even if an old relationship was a list."""
    if isinstance(value, (list, tuple)):
        return value[0] if value else None
    return value


def _set_session(user):
    """Store the minimum identity information needed by role routes."""
    role = (user.role or "").lower()
    session.clear()
    session["user_id"] = user.id
    session["username"] = user.username
    session["role"] = role

    if role == "student":
        student = _scalar(user.student)
        if student:
            session["student_id"] = student.id
            session["student_public_id"] = student.student_id
    elif role == "lecturer":
        lecturer = _scalar(user.lecturer)
        if lecturer:
            session["lecturer_id"] = lecturer.id
            session["lecturer_public_id"] = lecturer.lecturer_id


def _dashboard_for(role):
    if role == "admin":
        return url_for("admin.dashboard")
    if role == "lecturer":
        return url_for("lecturer.dashboard")
    if role == "student":
        return url_for("student.dashboard")
    return url_for("auth.login")


@auth_bp.route("/")
def index():
    """Send each signed-in user to their own dashboard."""
    if "user_id" in session:
        return redirect(_dashboard_for(session.get("role")))
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    form = LoginForm()
    if form.validate_on_submit():
        user = User.query.filter_by(username=form.username.data.strip()).first()

        if not user or not user.is_active or not user.check_password(form.password.data):
            flash("Invalid username or password.", "danger")
            return render_template("auth/login.html", form=form)

        _set_session(user)
        flash(f"Welcome back, {user.username}!", "success")
        return redirect(_dashboard_for(session["role"]))

    return render_template("auth/login.html", form=form)


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    form = RegisterForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        email = form.email.data.strip().lower()
        role = form.role.data.lower()

        if User.query.filter_by(username=username).first():
            flash("That username is already registered.", "danger")
            return redirect(url_for("auth.register"))
        if User.query.filter_by(email=email).first():
            flash("That email address is already registered.", "danger")
            return redirect(url_for("auth.register"))

        user = User(username=username, email=email, role=role, is_active=True)
        user.set_password(form.password.data)
        db.session.add(user)

        try:
            db.session.flush()

            if role == "student":
                next_number = Student.query.count() + 1
                while Student.query.filter_by(student_id=f"STU_{next_number:03d}").first():
                    next_number += 1
                student = Student(
                    user_id=user.id,
                    student_id=f"STU_{next_number:03d}",
                    full_name=form.full_name.data.strip(),
                    batch=(Batch.query.first().batch_name if Batch.query.first() else ""),
                )
                db.session.add(student)
            elif role == "lecturer":
                next_number = Lecturer.query.count() + 1
                while Lecturer.query.filter_by(lecturer_id=f"LECT_{next_number:03d}").first():
                    next_number += 1
                lecturer = Lecturer(
                    user_id=user.id,
                    lecturer_id=f"LECT_{next_number:03d}",
                    full_name=form.full_name.data.strip(),
                    department="Information Technology",
                )
                db.session.add(lecturer)

            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Registration failed because the account already exists.", "danger")
            return redirect(url_for("auth.register"))

        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("auth/register.html", form=form)


@auth_bp.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("auth.login"))
