import csv
import io
from datetime import datetime

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_from_directory,
    url_for,
)

from app import db
from app.decorators import role_required
from app.forms import AssignmentForm, AssignmentSearchForm, MarkEntryForm, SubmissionSearchForm
from app.helpers import flatten_assignment, flatten_submission, safe_relative_path
from app.models import Assignment, Batch, Course, Lecturer, LecturerCourse, Mark, Student, Submission

lecturer_bp = Blueprint("lecturer", __name__)


def _current_lecturer():
    lecturer = Lecturer.query.filter_by(user_id=int(session_user_id())).first()
    if not lecturer:
        flash("Lecturer profile not found. Please log in again.", "danger")
        return None
    return lecturer


def session_user_id():
    from flask import session

    return session.get("user_id")


def _parse_deadline(value):
    for pattern in ("%Y-%m-%d", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, pattern)
        except (TypeError, ValueError):
            continue
    return None


def _owned_assignment(assignment_id, lecturer):
    assignment = db.session.get(Assignment, assignment_id)
    if not assignment or not lecturer or assignment.lecturer_id != lecturer.id:
        abort(404)
    return assignment


def _assigned_course_ids(lecturer):
    return {
        link.course_id
        for link in LecturerCourse.query.filter_by(lecturer_id=lecturer.id).all()
    }


def _set_assignment_choices(form, lecturer):
    assigned_ids = _assigned_course_ids(lecturer)
    courses = Course.query.filter(Course.id.in_(assigned_ids)).order_by(Course.course_code).all()
    form.course.choices = [(str(course.id), f"{course.course_code} - {course.course_name}") for course in courses]
    form.batch.choices = [("", "All batches")] + [
        (str(batch.id), batch.batch_name) for batch in Batch.query.order_by(Batch.batch_name).all()
    ]
    form.lecturer.choices = [(str(lecturer.id), f"{lecturer.lecturer_id} - {lecturer.full_name}")]
    return courses


def _populate_assignment(assignment, form, lecturer, courses):
    deadline = _parse_deadline(form.deadline.data)
    if not deadline:
        flash("Please enter the deadline as YYYY-MM-DD.", "danger")
        return False
    if int(form.course.data) not in {course.id for course in courses}:
        flash("You are not assigned to that course.", "danger")
        return False

    assignment.title = form.title.data.strip()
    assignment.description = form.description.data or ""
    assignment.course_id = int(form.course.data)
    assignment.batch_id = int(form.batch.data) if form.batch.data else None
    assignment.lecturer_id = lecturer.id
    assignment.deadline = deadline
    assignment.file_types = form.file_types.data.strip() or "pdf,doc,docx,zip,jpg,png"
    assignment.max_file_size = form.max_file_size.data or 50
    assignment.status = form.status.data
    return True


@lecturer_bp.route("/")
@role_required("lecturer")
def dashboard():
    lecturer = _current_lecturer()
    if not lecturer:
        return redirect(url_for("auth.logout"))

    assignments = (
        Assignment.query.filter_by(lecturer_id=lecturer.id)
        .order_by(Assignment.created_date.desc())
        .all()
    )
    views = [flatten_assignment(assignment) for assignment in assignments]

    submission_ids = [submission.id for assignment in assignments for submission in assignment.submissions]
    marked_count = (
        Mark.query.filter(Mark.submission_id.in_(submission_ids)).count() if submission_ids else 0
    )

    return render_template(
        "lecturer/dashboard.html",
        lecturer_full_name=lecturer.full_name,
        lecturer_id=lecturer.lecturer_id,
        total_courses=LecturerCourse.query.filter_by(lecturer_id=lecturer.id).count(),
        assignments=views,
        pending_marking=max(len(submission_ids) - marked_count, 0),
        completed_marking=marked_count,
    )


@lecturer_bp.route("/courses")
@role_required("lecturer")
def courses():
    lecturer = _current_lecturer()
    if not lecturer:
        return redirect(url_for("auth.logout"))

    links = LecturerCourse.query.filter_by(lecturer_id=lecturer.id).all()
    course_list = []
    for link in links:
        course = link.course
        if course:
            course_list.append(
                {
                    "course_code": course.course_code,
                    "course_name": course.course_name,
                    "lecturer_name": lecturer.full_name,
                }
            )
    return render_template(
        "lecturer/courses.html",
        courses=course_list,
        total_courses=len(course_list),
    )


@lecturer_bp.route("/assignments")
@role_required("lecturer")
def assignments():
    lecturer = _current_lecturer()
    if not lecturer:
        return redirect(url_for("auth.logout"))

    form = AssignmentSearchForm(formdata=request.args)
    form.course.choices = [("", "All courses")] + [
        (str(course.id), f"{course.course_code} - {course.course_name}")
        for course in Course.query.filter(Course.id.in_(_assigned_course_ids(lecturer))).order_by(Course.course_code)
    ]
    form.batch.choices = [("", "All batches")] + [
        (str(batch.id), batch.batch_name) for batch in Batch.query.order_by(Batch.batch_name)
    ]

    query = Assignment.query.filter_by(lecturer_id=lecturer.id)
    title = request.args.get("assignment_title", "").strip()
    course_id = request.args.get("course", "").strip()
    batch_id = request.args.get("batch", "").strip()
    if title:
        query = query.filter(Assignment.title.contains(title))
    if course_id:
        query = query.filter_by(course_id=int(course_id))
    if batch_id:
        query = query.filter_by(batch_id=int(batch_id))

    views = [flatten_assignment(assignment) for assignment in query.order_by(Assignment.deadline).all()]
    marking_status = request.args.get("marking_status", "").strip()
    if marking_status == "pending":
        views = [view for view in views if view["marked_count"] == 0]
    elif marking_status == "partial":
        views = [view for view in views if 0 < view["marked_count"] < view["total_submissions"]]
    elif marking_status == "marked":
        views = [view for view in views if view["total_submissions"] and view["marked_count"] == view["total_submissions"]]

    return render_template("lecturer/assignments.html", assignments=views, form=form)


@lecturer_bp.route("/assignments/create", methods=["GET", "POST"])
@role_required("lecturer")
def create_assignment():
    lecturer = _current_lecturer()
    if not lecturer:
        return redirect(url_for("auth.logout"))

    form = AssignmentForm()
    courses = _set_assignment_choices(form, lecturer)
    if not courses:
        flash("Ask an administrator to assign you to a course before creating assignments.", "warning")
    if form.validate_on_submit():
        assignment = Assignment()
        if _populate_assignment(assignment, form, lecturer, courses):
            db.session.add(assignment)
            db.session.commit()
            flash("Assignment created.", "success")
            return redirect(url_for("lecturer.assignments"))
    return render_template(
        "_form.html",
        title="Create Assignment",
        form=form,
        back_url=url_for("lecturer.assignments"),
    )


@lecturer_bp.route("/assignments/<int:assignment_id>/edit", methods=["GET", "POST"])
@role_required("lecturer")
def edit_assignment(assignment_id):
    lecturer = _current_lecturer()
    if not lecturer:
        return redirect(url_for("auth.logout"))
    assignment = _owned_assignment(assignment_id, lecturer)

    form = AssignmentForm(
        title=assignment.title,
        description=assignment.description or "",
        course=str(assignment.course_id),
        batch=str(assignment.batch_id or ""),
        lecturer=str(lecturer.id),
        deadline=assignment.deadline.strftime("%Y-%m-%d") if assignment.deadline else "",
        file_types=assignment.file_types or "",
        max_file_size=assignment.max_file_size or 50,
        status=assignment.status or "active",
    )
    courses = _set_assignment_choices(form, lecturer)
    if form.validate_on_submit():
        if _populate_assignment(assignment, form, lecturer, courses):
            db.session.commit()
            flash("Assignment updated.", "success")
            return redirect(url_for("lecturer.assignments"))
    return render_template(
        "_form.html",
        title="Edit Assignment",
        form=form,
        back_url=url_for("lecturer.assignments"),
    )


@lecturer_bp.route("/assignments/<int:assignment_id>/toggle", methods=["POST"])
@role_required("lecturer")
def deactivate_assignment(assignment_id):
    lecturer = _current_lecturer()
    if not lecturer:
        return redirect(url_for("auth.logout"))
    assignment = _owned_assignment(assignment_id, lecturer)
    assignment.status = "inactive" if assignment.status == "active" else "active"
    db.session.commit()
    flash("Assignment status updated.", "success")
    return redirect(url_for("lecturer.assignments"))


@lecturer_bp.route("/assignments/<int:assignment_id>/submissions")
@role_required("lecturer")
def submissions(assignment_id):
    lecturer = _current_lecturer()
    if not lecturer:
        return redirect(url_for("auth.logout"))
    assignment = _owned_assignment(assignment_id, lecturer)

    form = SubmissionSearchForm(formdata=request.args)
    query = Submission.query.filter_by(assignment_id=assignment.id).join(Student)

    student_id = request.args.get("student_id", "").strip()
    course_code = request.args.get("course_code", "").strip()
    submitted_on = request.args.get("submission_date", "").strip()
    marking_status = request.args.get("marking_status", "").strip()
    overdue = request.args.get("overdue", "").strip()

    if student_id:
        query = query.filter(Student.student_id.contains(student_id))
    if course_code:
        query = query.join(Assignment).join(Course).filter(Course.course_code.contains(course_code.upper()))
    if submitted_on:
        try:
            start = datetime.strptime(submitted_on, "%Y-%m-%d")
            end = start.replace(hour=23, minute=59, second=59)
            query = query.filter(Submission.submission_date.between(start, end))
        except ValueError:
            flash("Use YYYY-MM-DD for the submission date filter.", "warning")
    if marking_status == "marked":
        query = query.filter(db.session.query(Mark.id).filter(Mark.submission_id == Submission.id).exists())
    elif marking_status == "pending":
        query = query.filter(~db.session.query(Mark.id).filter(Mark.submission_id == Submission.id).exists())
    if overdue == "1":
        query = query.filter(Submission.is_late.is_(True))
    elif overdue == "0":
        query = query.filter(Submission.is_late.is_(False))

    all_submissions = Submission.query.filter_by(assignment_id=assignment.id).all()
    marked_count = sum(1 for submission in all_submissions if getattr(submission, "mark", None))

    return render_template(
        "lecturer/submissions.html",
        assignment=flatten_assignment(assignment),
        submissions_list=[flatten_submission(submission) for submission in query.order_by(Submission.submission_date.desc()).all()],
        form=form,
        pending_count=len(all_submissions) - marked_count,
        completed_count=marked_count,
    )


@lecturer_bp.route("/download/<path:filename>")
@role_required("lecturer")
def download_file(filename):
    lecturer = _current_lecturer()
    if not lecturer:
        return redirect(url_for("auth.logout"))
    relative = safe_relative_path(filename)
    submission = Submission.query.filter_by(file_path=relative).first() if relative else None
    if not submission or submission.assignment.lecturer_id != lecturer.id:
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], relative, as_attachment=True)


@lecturer_bp.route("/submissions/<int:submission_id>/marks", methods=["GET", "POST"])
@role_required("lecturer")
def enter_marks(submission_id):
    lecturer = _current_lecturer()
    if not lecturer:
        return redirect(url_for("auth.logout"))
    submission = db.session.get(Submission, submission_id) or abort(404)
    assignment = _owned_assignment(submission.assignment_id, lecturer)
    existing = submission.mark

    form = MarkEntryForm()
    if form.validate_on_submit():
        if existing:
            existing.marks = form.marks.data
            existing.feedback = form.feedback.data or ""
            existing.lecturer_id = lecturer.id
            existing.marked_at = datetime.utcnow()
        else:
            db.session.add(
                Mark(
                    submission_id=submission.id,
                    lecturer_id=lecturer.id,
                    marks=form.marks.data,
                    max_marks=100,
                    feedback=form.feedback.data or "",
                )
            )
        db.session.commit()
        flash("Marks and feedback saved.", "success")
        return redirect(url_for("lecturer.submissions", assignment_id=assignment.id))

    if existing and request.method == "GET":
        form.marks.data = existing.marks
        form.feedback.data = existing.feedback or ""

    return render_template(
        "lecturer/enter_marks.html",
        assignment=flatten_assignment(assignment),
        submission=flatten_submission(submission),
        existing_mark=existing,
        form=form,
    )


@lecturer_bp.route("/assignments/<int:assignment_id>/marks.csv")
@role_required("lecturer")
def export_marks(assignment_id):
    lecturer = _current_lecturer()
    if not lecturer:
        return redirect(url_for("auth.logout"))
    assignment = _owned_assignment(assignment_id, lecturer)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Student ID", "Student Name", "Assignment", "Marks", "Feedback", "Submitted", "Marked at"])
    for submission in Assignment.query.get(assignment.id).submissions:
        mark = submission.mark
        writer.writerow(
            [
                submission.student.student_id if submission.student else "—",
                submission.student.full_name if submission.student else "—",
                assignment.title,
                mark.marks if mark else "",
                mark.feedback if mark else "",
                submission.submission_date.strftime("%Y-%m-%d") if submission.submission_date else "",
                mark.marked_at.strftime("%Y-%m-%d") if mark and mark.marked_at else "",
            ]
        )

    safe_title = "".join(char for char in assignment.title if char.isalnum() or char in "-_")[:40]
    return current_app.response_class(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="marks_{safe_title or assignment.id}.csv"'},
    )
