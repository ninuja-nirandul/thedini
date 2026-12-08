import os

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    send_from_directory,
    url_for,
)
from werkzeug.utils import secure_filename

from app import db
from app.decorators import role_required
from app.forms import SubmissionForm
from app.helpers import (
    allowed_extensions,
    batch_name_for,
    deadline_remaining,
    ensure_upload_dir,
    flatten_assignment,
    flatten_mark,
    flatten_submission,
    make_upload_path,
    safe_relative_path,
)
from app.models import Assignment, Batch, Mark, Student, Submission

student_bp = Blueprint("student", __name__)


def _current_student():
    student = Student.query.filter_by(user_id=int(current_user_id())).first()
    if not student:
        flash("Student profile not found. Please log in again.", "danger")
        return None
    return student


def current_user_id():
    from flask import session

    return session.get("user_id")


def _visible_assignments(student):
    """Active assignments for the student's batch (plus batch-independent ones)."""
    query = Assignment.query.filter_by(status="active")
    batch = Batch.query.filter_by(batch_name=student.batch).first() if student.batch else None
    if batch:
        query = query.filter(
            ((Assignment.batch_id == batch.id) | (Assignment.batch_id.is_(None)))
        )
    return query.order_by(Assignment.deadline.asc()).all()


def _get_assignment(assignment_id, student):
    assignment = db.session.get(Assignment, assignment_id)
    if not assignment or assignment.status != "active":
        abort(404)
    if assignment.batch_id:
        batch = batch_name_for(assignment.batch_id)
        if student.batch and batch and batch != student.batch:
            abort(404)
    return assignment


@student_bp.route("/")
@role_required("student")
def dashboard():
    student = _current_student()
    if not student:
        return redirect(url_for("auth.logout"))

    assignments = []
    for assignment in _visible_assignments(student):
        view = flatten_assignment(assignment)
        view["remaining"] = deadline_remaining(assignment.deadline)
        submission = Submission.query.filter_by(
            assignment_id=assignment.id, student_id=student.id
        ).order_by(Submission.version.desc()).first()
        view["has_submitted"] = submission is not None
        view["submission"] = flatten_submission(submission) if submission else None
        assignments.append(view)

    submissions = (
        Submission.query.filter_by(student_id=student.id)
        .order_by(Submission.submission_date.desc())
        .all()
    )
    marks = (
        Mark.query.join(Submission)
        .filter(Submission.student_id == student.id)
        .order_by(Mark.marked_at.desc())
        .all()
    )

    return render_template(
        "student/dashboard.html",
        student=student,
        assignments=assignments,
        submissions=[flatten_submission(submission) for submission in submissions],
        marks=[flatten_mark(mark) for mark in marks],
    )


@student_bp.route("/courses")
@role_required("student")
def courses():
    student = _current_student()
    if not student:
        return redirect(url_for("auth.logout"))

    assignment_views = []
    for assignment in _visible_assignments(student):
        view = flatten_assignment(assignment)
        view["my_submission_count"] = Submission.query.filter_by(
            assignment_id=assignment.id, student_id=student.id
        ).count()
        assignment_views.append(view)

    return render_template("student/courses.html", assignments=assignment_views)


@student_bp.route("/submit/<int:assignment_id>", methods=["GET", "POST"])
@role_required("student")
def submit_assignment(assignment_id):
    student = _current_student()
    if not student:
        return redirect(url_for("auth.logout"))
    assignment = _get_assignment(assignment_id, student)

    form = SubmissionForm()
    existing = (
        Submission.query.filter_by(assignment_id=assignment.id, student_id=student.id)
        .order_by(Submission.version.desc())
        .first()
    )

    if form.validate_on_submit():
        uploaded = form.file.data
        filename = secure_filename(uploaded.filename or "")
        if not filename:
            flash("Please choose a file with a valid name.", "danger")
        else:
            extension = filename.rsplit(".", 1)[1].lower() if "." in filename else ""
            permitted = allowed_extensions(assignment.file_types)
            if extension not in permitted:
                flash(
                    "That file type is not allowed for this assignment: "
                    + ", ".join(sorted(permitted)),
                    "danger",
                )
            else:
                uploaded.seek(0, os.SEEK_END)
                size = uploaded.tell()
                uploaded.seek(0)
                max_bytes = min(
                    current_app.config.get("MAX_CONTENT_LENGTH", 50 * 1024 * 1024),
                    (assignment.max_file_size or 50) * 1024 * 1024,
                )
                if size > max_bytes:
                    flash("The file is larger than the allowed upload size.", "danger")
                else:
                    latest_version = existing.version if existing else 0
                    relative_path = make_upload_path(
                        assignment.course_rel.course_code if assignment.course_rel else "general",
                        batch_name_for(assignment.batch_id) or "all-batches",
                        student.student_id,
                        latest_version + 1,
                        filename,
                    )
                    target = ensure_upload_dir(current_app.config["UPLOAD_FOLDER"], relative_path)
                    uploaded.save(target)

                    submission = Submission(
                        assignment_id=assignment.id,
                        student_id=student.id,
                        file_path=relative_path,
                        original_filename=filename,
                        file_size=size,
                        submission_date=current_utcnow(),
                        is_late=bool(
                            assignment.deadline and current_utcnow() > assignment.deadline
                        ),
                        version=latest_version + 1,
                    )
                    db.session.add(submission)
                    db.session.commit()
                    flash(f"Version {submission.version} uploaded successfully.", "success")
                    return redirect(url_for("student.dashboard"))

    assignment_view = flatten_assignment(assignment)
    return render_template(
        "student/submit_assignment.html",
        assignment=assignment_view,
        form=form,
        existing=flatten_submission(existing) if existing else None,
    )


def current_utcnow():
    from datetime import datetime

    return datetime.utcnow()


@student_bp.route("/download/<path:filename>")
@role_required("student")
def download_file(filename):
    student = _current_student()
    if not student:
        return redirect(url_for("auth.logout"))
    relative = safe_relative_path(filename)
    submission = Submission.query.filter_by(file_path=relative, student_id=student.id).first() if relative else None
    if not submission:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], relative, as_attachment=True)


@student_bp.route("/marks")
@role_required("student")
def marks():
    student = _current_student()
    if not student:
        return redirect(url_for("auth.logout"))
    mark_rows = (
        Mark.query.join(Submission)
        .filter(Submission.student_id == student.id)
        .order_by(Mark.marked_at.desc())
        .all()
    )
    return render_template("student/marks.html", marks_list=[flatten_mark(mark) for mark in mark_rows])
