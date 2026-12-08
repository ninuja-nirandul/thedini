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
from app.forms import (
    AssignmentForm,
    AssignmentSearchForm,
    BatchForm,
    CourseBatchForm,
    CourseForm,
    LecturerForm,
    LecturerSearchForm,
    MarkEntryForm,
    StudentForm,
    StudentSearchForm,
    SubmissionSearchForm,
)
from app.helpers import (
    allowed_extensions,
    deadline_remaining,
    flatten_assignment,
    flatten_mark,
    flatten_submission,
    safe_relative_path,
)
from app.models import (
    Assignment,
    Batch,
    Course,
    Lecturer,
    LecturerCourse,
    Mark,
    Student,
    Submission,
    User,
)

admin_bp = Blueprint("admin", __name__)


def _parse_deadline(value):
    for pattern in ("%Y-%m-%d", "%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M"):
        try:
            return datetime.strptime(value, pattern)
        except (TypeError, ValueError):
            continue
    return None


def _set_assignment_choices(form, lecturer_choices=None):
    form.course.choices = [("", "Select course")] + [
        (str(course.id), f"{course.course_code} - {course.course_name}")
        for course in Course.query.order_by(Course.course_code).all()
    ]
    form.batch.choices = [("", "Select batch")] + [
        (str(batch.id), batch.batch_name) for batch in Batch.query.order_by(Batch.batch_name).all()
    ]
    if hasattr(form, "lecturer"):
        form.lecturer.choices = lecturer_choices or [("", "Select lecturer")] + [
            (str(lecturer.id), f"{lecturer.lecturer_id} - {lecturer.full_name}")
            for lecturer in Lecturer.query.order_by(Lecturer.full_name).all()
        ]


def _populate_assignment(assignment, form):
    deadline = _parse_deadline(form.deadline.data)
    if not deadline:
        flash("Please enter the deadline as YYYY-MM-DD.", "danger")
        return False

    assignment.title = form.title.data.strip()
    assignment.description = form.description.data or ""
    assignment.course_id = int(form.course.data)
    assignment.batch_id = int(form.batch.data) if form.batch.data else None
    assignment.lecturer_id = int(form.lecturer.data)
    assignment.deadline = deadline
    assignment.file_types = form.file_types.data.strip() or "pdf,doc,docx,zip,jpg,png"
    assignment.max_file_size = form.max_file_size.data or 50
    assignment.status = form.status.data
    return True


@admin_bp.route("/")
@role_required("admin")
def dashboard():
    submissions = Submission.query.order_by(Submission.submission_date.desc()).all()
    marked_ids = {mark.submission_id for mark in Mark.query.all()}
    marked = sum(1 for submission in submissions if submission.id in marked_ids)

    return render_template(
        "admin/dashboard.html",
        total_assignments=Assignment.query.filter_by(status="active").count(),
        total_students=Student.query.count(),
        total_lecturers=Lecturer.query.count(),
        total_courses=Course.query.count(),
        total_batches=Batch.query.count(),
        submitted=len(submissions),
        pending=len(submissions) - marked,
        marked=marked,
        late=sum(1 for submission in submissions if submission.is_late),
        recent_submissions=[flatten_submission(submission) for submission in submissions[:10]],
    )


@admin_bp.route("/courses")
@role_required("admin")
def courses():
    return render_template("admin/courses.html", courses=Course.query.order_by(Course.course_code).all())


@admin_bp.route("/courses/add", methods=["GET", "POST"])
@role_required("admin")
def add_course():
    form = CourseForm()
    if form.validate_on_submit():
        if Course.query.filter_by(course_code=form.course_code.data.strip().upper()).first():
            flash("A course with that code already exists.", "danger")
        else:
            course = Course(
                course_code=form.course_code.data.strip().upper(),
                course_name=form.course_name.data.strip(),
                description=form.description.data or "",
                credits=form.credits.data or 3,
            )
            db.session.add(course)
            db.session.commit()
            flash("Course added.", "success")
            return redirect(url_for("admin.courses"))
    return render_template("_form.html", title="Add Course", form=form, back_url=url_for("admin.courses"))


@admin_bp.route("/courses/<int:course_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_course(course_id):
    course = db.session.get(Course, course_id) or abort(404)
    form = CourseForm(obj=course)
    if form.validate_on_submit():
        duplicate = Course.query.filter_by(course_code=form.course_code.data.strip().upper()).first()
        if duplicate and duplicate.id != course.id:
            flash("A course with that code already exists.", "danger")
        else:
            form.populate_obj(course)
            course.course_code = course.course_code.strip().upper()
            db.session.commit()
            flash("Course updated.", "success")
            return redirect(url_for("admin.courses"))
    return render_template("_form.html", title="Edit Course", form=form, back_url=url_for("admin.courses"))


@admin_bp.route("/courses/<int:course_id>/delete", methods=["POST"])
@role_required("admin")
def delete_course(course_id):
    course = db.session.get(Course, course_id) or abort(404)
    for assignment in list(course.assignments):
        _delete_assignment_records(assignment)
    db.session.delete(course)
    db.session.commit()
    flash("Course and its assignments were deleted.", "success")
    return redirect(url_for("admin.courses"))


@admin_bp.route("/batches")
@role_required("admin")
def batches():
    return render_template("admin/batches.html", batches=Batch.query.order_by(Batch.batch_name).all())


@admin_bp.route("/batches/add", methods=["GET", "POST"])
@role_required("admin")
def add_batch():
    form = BatchForm()
    if form.validate_on_submit():
        name = form.batch_name.data.strip()
        if Batch.query.filter_by(batch_name=name).first():
            flash("A batch with that name already exists.", "danger")
        else:
            batch = Batch(
                batch_name=name,
                description=form.description.data or "",
                start_year=form.start_year.data,
                end_year=form.end_year.data,
            )
            db.session.add(batch)
            db.session.commit()
            flash("Batch added.", "success")
            return redirect(url_for("admin.batches"))
    return render_template("_form.html", title="Add Batch", form=form, back_url=url_for("admin.batches"))


@admin_bp.route("/batches/<int:batch_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_batch(batch_id):
    batch = db.session.get(Batch, batch_id) or abort(404)
    form = BatchForm(obj=batch)
    if form.validate_on_submit():
        form.populate_obj(batch)
        db.session.commit()
        flash("Batch updated.", "success")
        return redirect(url_for("admin.batches"))
    return render_template("_form.html", title="Edit Batch", form=form, back_url=url_for("admin.batches"))


@admin_bp.route("/batches/<int:batch_id>/delete", methods=["POST"])
@role_required("admin")
def delete_batch(batch_id):
    batch = db.session.get(Batch, batch_id) or abort(404)
    for assignment in Assignment.query.filter_by(batch_id=batch.id).all():
        assignment.batch_id = None
    for link in LecturerCourse.query.filter_by(batch_id=batch.id).all():
        link.batch_id = None
    db.session.delete(batch)
    db.session.commit()
    flash("Batch deleted. Existing assignments are now available to all batches.", "success")
    return redirect(url_for("admin.batches"))


@admin_bp.route("/lecturers")
@role_required("admin")
def lecturers():
    form = LecturerSearchForm(formdata=request.args)
    form.course.choices = [("", "All courses")] + [
        (str(course.id), course.course_code) for course in Course.query.order_by(Course.course_code)
    ]
    query = Lecturer.query.join(User)
    lecturer_id = request.args.get("lecturer_id", "").strip()
    lecturer_name = request.args.get("lecturer_name", "").strip()
    if lecturer_id:
        query = query.filter(Lecturer.lecturer_id.contains(lecturer_id))
    if lecturer_name:
        query = query.filter(Lecturer.full_name.contains(lecturer_name))
    return render_template("admin/lecturers.html", lecturers=query.order_by(Lecturer.full_name).all(), form=form)


@admin_bp.route("/lecturers/add", methods=["GET", "POST"])
@role_required("admin")
def add_lecturer():
    form = LecturerForm()
    if form.validate_on_submit():
        if not form.password.data:
            form.password.errors = ["A password is required when creating a lecturer."]
        elif User.query.filter_by(username=form.username.data.strip()).first():
            flash("That username is already registered.", "danger")
        elif User.query.filter_by(email=form.email.data.strip().lower()).first():
            flash("That email is already registered.", "danger")
        elif Lecturer.query.filter_by(lecturer_id=form.lecturer_id.data.strip()).first():
            flash("That lecturer ID already exists.", "danger")
        else:
            user = User(
                username=form.username.data.strip(),
                email=form.email.data.strip().lower(),
                role="lecturer",
                is_active=True,
            )
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.flush()
            db.session.add(
                Lecturer(
                    user_id=user.id,
                    lecturer_id=form.lecturer_id.data.strip(),
                    full_name=form.full_name.data.strip(),
                    department=form.department.data or "Information Technology",
                )
            )
            db.session.commit()
            flash("Lecturer added.", "success")
            return redirect(url_for("admin.lecturers"))
    return render_template("_form.html", title="Add Lecturer", form=form, back_url=url_for("admin.lecturers"))


@admin_bp.route("/lecturers/<int:lecturer_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_lecturer(lecturer_id):
    lecturer = db.session.get(Lecturer, lecturer_id) or abort(404)
    user = lecturer.user
    form = LecturerForm(
        username=user.username,
        email=user.email,
        lecturer_id=lecturer.lecturer_id,
        full_name=lecturer.full_name,
        department=lecturer.department or "",
    )
    if form.validate_on_submit():
        user.username = form.username.data.strip()
        user.email = form.email.data.strip().lower()
        lecturer.lecturer_id = form.lecturer_id.data.strip()
        lecturer.full_name = form.full_name.data.strip()
        lecturer.department = form.department.data or "Information Technology"
        if form.password.data:
            user.set_password(form.password.data)
        db.session.commit()
        flash("Lecturer updated.", "success")
        return redirect(url_for("admin.lecturers"))
    return render_template("_form.html", title="Edit Lecturer", form=form, back_url=url_for("admin.lecturers"))


@admin_bp.route("/lecturers/<int:lecturer_id>/delete", methods=["POST"])
@role_required("admin")
def delete_lecturer(lecturer_id):
    lecturer = db.session.get(Lecturer, lecturer_id) or abort(404)
    if Assignment.query.filter_by(lecturer_id=lecturer.id).count():
        flash("Reassign this lecturer's assignments before deleting the account.", "danger")
        return redirect(url_for("admin.lecturers"))
    user = lecturer.user
    replacement = Lecturer.query.filter(Lecturer.id != lecturer.id).first()
    for mark in Mark.query.filter_by(lecturer_id=lecturer.id).all():
        if replacement:
            mark.lecturer_id = replacement.id
        else:
            db.session.delete(mark)
    LecturerCourse.query.filter_by(lecturer_id=lecturer.id).delete()
    db.session.delete(lecturer)
    db.session.delete(user)
    db.session.commit()
    flash("Lecturer deleted.", "success")
    return redirect(url_for("admin.lecturers"))


@admin_bp.route("/students")
@role_required("admin")
def students():
    form = StudentSearchForm(formdata=request.args)
    form.course.choices = [("", "All courses")] + [
        (str(course.id), course.course_code) for course in Course.query.order_by(Course.course_code)
    ]
    form.batch.choices = [("", "All batches")] + [
        (str(batch.id), batch.batch_name) for batch in Batch.query.order_by(Batch.batch_name)
    ]
    query = Student.query.join(User)
    student_id = request.args.get("student_id", "").strip()
    student_name = request.args.get("student_name", "").strip()
    batch_id = request.args.get("batch", "").strip()
    if student_id:
        query = query.filter(Student.student_id.contains(student_id))
    if student_name:
        query = query.filter(Student.full_name.contains(student_name))
    if batch_id:
        batch = db.session.get(Batch, int(batch_id))
        if batch:
            query = query.filter(Student.batch == batch.batch_name)
    return render_template("admin/students.html", students=query.order_by(Student.student_id).all(), form=form)


@admin_bp.route("/students/add", methods=["GET", "POST"])
@role_required("admin")
def add_student():
    form = StudentForm()
    form.batch.choices = [("", "No batch")] + [
        (batch.batch_name, batch.batch_name) for batch in Batch.query.order_by(Batch.batch_name)
    ]
    if form.validate_on_submit():
        if not form.password.data:
            form.password.errors = ["A password is required when creating a student."]
        elif User.query.filter_by(username=form.username.data.strip()).first():
            flash("That username is already registered.", "danger")
        elif User.query.filter_by(email=form.email.data.strip().lower()).first():
            flash("That email is already registered.", "danger")
        elif Student.query.filter_by(student_id=form.student_id.data.strip()).first():
            flash("That student ID already exists.", "danger")
        else:
            user = User(
                username=form.username.data.strip(),
                email=form.email.data.strip().lower(),
                role="student",
                is_active=True,
            )
            user.set_password(form.password.data)
            db.session.add(user)
            db.session.flush()
            db.session.add(
                Student(
                    user_id=user.id,
                    student_id=form.student_id.data.strip(),
                    full_name=form.full_name.data.strip(),
                    batch=form.batch.data or "",
                )
            )
            db.session.commit()
            flash("Student added.", "success")
            return redirect(url_for("admin.students"))
    return render_template("_form.html", title="Add Student", form=form, back_url=url_for("admin.students"))


@admin_bp.route("/students/<int:student_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_student(student_id):
    student = db.session.get(Student, student_id) or abort(404)
    user = student.user
    form = StudentForm(
        username=user.username,
        email=user.email,
        student_id=student.student_id,
        full_name=student.full_name,
        batch=student.batch or "",
    )
    form.batch.choices = [("", "No batch")] + [
        (batch.batch_name, batch.batch_name) for batch in Batch.query.order_by(Batch.batch_name)
    ]
    if form.validate_on_submit():
        user.username = form.username.data.strip()
        user.email = form.email.data.strip().lower()
        student.student_id = form.student_id.data.strip()
        student.full_name = form.full_name.data.strip()
        student.batch = form.batch.data or ""
        if form.password.data:
            user.set_password(form.password.data)
        db.session.commit()
        flash("Student updated.", "success")
        return redirect(url_for("admin.students"))
    return render_template("_form.html", title="Edit Student", form=form, back_url=url_for("admin.students"))


@admin_bp.route("/students/<int:student_id>/delete", methods=["POST"])
@role_required("admin")
def delete_student(student_id):
    student = db.session.get(Student, student_id) or abort(404)
    user = student.user
    for submission in Submission.query.filter_by(student_id=student.id).all():
        if getattr(submission, "mark", None):
            db.session.delete(submission.mark)
        db.session.delete(submission)
    db.session.delete(student)
    db.session.delete(user)
    db.session.commit()
    flash("Student deleted.", "success")
    return redirect(url_for("admin.students"))


@admin_bp.route("/assignments")
@role_required("admin")
def assignments():
    form = AssignmentSearchForm(formdata=request.args)
    _set_assignment_choices(form)
    query = Assignment.query
    title = request.args.get("assignment_title", "").strip()
    course_id = request.args.get("course", "").strip()
    batch_id = request.args.get("batch", "").strip()
    if title:
        query = query.filter(Assignment.title.contains(title))
    if course_id:
        query = query.filter_by(course_id=int(course_id))
    if batch_id:
        query = query.filter_by(batch_id=int(batch_id))
    return render_template(
        "admin/assignments.html",
        assignments=[flatten_assignment(a) for a in query.order_by(Assignment.deadline).all()],
        form=form,
    )


@admin_bp.route("/assignments/add", methods=["GET", "POST"])
@role_required("admin")
def add_assignment():
    form = AssignmentForm()
    _set_assignment_choices(form)
    if form.validate_on_submit():
        assignment = Assignment()
        if _populate_assignment(assignment, form):
            db.session.add(assignment)
            db.session.commit()
            flash("Assignment added.", "success")
            return redirect(url_for("admin.assignments"))
    return render_template("_form.html", title="Add Assignment", form=form, back_url=url_for("admin.assignments"))


@admin_bp.route("/assignments/<int:assignment_id>/edit", methods=["GET", "POST"])
@role_required("admin")
def edit_assignment(assignment_id):
    assignment = db.session.get(Assignment, assignment_id) or abort(404)
    form = AssignmentForm(
        title=assignment.title,
        description=assignment.description or "",
        course=str(assignment.course_id),
        batch=str(assignment.batch_id or ""),
        lecturer=str(assignment.lecturer_id),
        deadline=assignment.deadline.strftime("%Y-%m-%d") if assignment.deadline else "",
        file_types=assignment.file_types or "",
        max_file_size=assignment.max_file_size or 50,
        status=assignment.status or "active",
    )
    _set_assignment_choices(form)
    if form.validate_on_submit():
        if _populate_assignment(assignment, form):
            db.session.commit()
            flash("Assignment updated.", "success")
            return redirect(url_for("admin.assignments"))
    return render_template("_form.html", title="Edit Assignment", form=form, back_url=url_for("admin.assignments"))


def _delete_assignment_records(assignment):
    for submission in list(assignment.submissions):
        if getattr(submission, "mark", None):
            db.session.delete(submission.mark)
    db.session.delete(assignment)


@admin_bp.route("/assignments/<int:assignment_id>/toggle", methods=["POST"])
@role_required("admin")
def deactivate_assignment(assignment_id):
    assignment = db.session.get(Assignment, assignment_id) or abort(404)
    assignment.status = "inactive" if assignment.status == "active" else "active"
    db.session.commit()
    flash("Assignment status updated.", "success")
    return redirect(url_for("admin.assignments"))


@admin_bp.route("/assign-lecturer", methods=["GET", "POST"])
@role_required("admin")
def assign_lecturer():
    form = CourseBatchForm()
    form.lecturer.choices = [("", "Select lecturer")] + [
        (str(lecturer.id), f"{lecturer.lecturer_id} - {lecturer.full_name}")
        for lecturer in Lecturer.query.order_by(Lecturer.full_name)
    ]
    form.course.choices = [("", "Select course")] + [
        (str(course.id), f"{course.course_code} - {course.course_name}")
        for course in Course.query.order_by(Course.course_code)
    ]
    form.batch.choices = [("", "All batches")] + [
        (str(batch.id), batch.batch_name) for batch in Batch.query.order_by(Batch.batch_name)
    ]
    if form.validate_on_submit():
        lecturer_id = int(form.lecturer.data)
        course_id = int(form.course.data)
        batch_id = int(form.batch.data) if form.batch.data else None
        existing = LecturerCourse.query.filter_by(lecturer_id=lecturer_id, course_id=course_id).first()
        if existing:
            existing.batch_id = batch_id
            flash(" lecturer assignment updated.", "success")
        else:
            db.session.add(LecturerCourse(lecturer_id=lecturer_id, course_id=course_id, batch_id=batch_id))
            flash("Lecturer assigned to course.", "success")
        db.session.commit()
        return redirect(url_for("admin.lecturers"))
    return render_template("_form.html", title="Assign Lecturer to Course", form=form, back_url=url_for("admin.lecturers"))


@admin_bp.route("/submissions")
@role_required("admin")
def submissions():
    form = SubmissionSearchForm(formdata=request.args)
    query = Submission.query.join(Student).join(Assignment).join(Course)
    student_id = request.args.get("student_id", "").strip()
    course_code = request.args.get("course_code", "").strip()
    submitted_on = request.args.get("submission_date", "").strip()
    marking_status = request.args.get("marking_status", "").strip()
    overdue = request.args.get("overdue", "").strip()

    if student_id:
        query = query.filter(Student.student_id.contains(student_id))
    if course_code:
        query = query.filter(Course.course_code.contains(course_code.upper()))
    if submitted_on:
        try:
            start = datetime.strptime(submitted_on, "%Y-%m-%d")
            end = datetime.strptime(submitted_on, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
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

    return render_template(
        "admin/submissions.html",
        submissions=[flatten_submission(submission) for submission in query.order_by(Submission.submission_date.desc()).all()],
        form=form,
    )


@admin_bp.route("/download/<path:filename>")
@role_required("admin")
def download_file(filename):
    relative = safe_relative_path(filename)
    if not relative or not Submission.query.filter_by(file_path=relative).first():
        abort(404)
    return send_from_directory(current_app.config["UPLOAD_FOLDER"], relative, as_attachment=True)


@admin_bp.route("/reports")
@role_required("admin")
def reports():
    marks = Mark.query.order_by(Mark.marked_at.desc()).all()
    by_course = {}
    by_student = {}
    for mark in marks:
        row = flatten_mark(mark)
        course_key = row["course_code"]
        course_bucket = by_course.setdefault(course_key, {"course": f"{row['course_code']} - {row['course_name']}", "rows": []})
        course_bucket["rows"].append(row)
        student = mark.submission.student
        student_key = student.student_id if student else "—"
        student_bucket = by_student.setdefault(student_key, {"student": f"{student_key} - {student.full_name if student else 'Unknown'}", "rows": []})
        student_bucket["rows"].append(row)
    return render_template("admin/reports.html", by_course=by_course, by_student=by_student, total_marks=len(marks))


@admin_bp.route("/reports/export/<report_type>")
@role_required("admin")
def export_report(report_type):
    if report_type not in {"course", "student"}:
        abort(404)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["Report", "Assignment", "Course", "Student", "Marks", "Max marks", "Feedback", "Marked at"])

    student = None
    for mark in Mark.query.order_by(Mark.marked_at.desc()):
        row = flatten_mark(mark)
        submission = mark.submission
        student = submission.student if submission else None
        writer.writerow([
            report_type.title(),
            row["assignment_title"],
            f"{row['course_code']} - {row['course_name']}",
            student.student_id if student else "—",
            row["marks"],
            row["max_marks"],
            row["feedback"],
            row["marked_at_text"],
        ])

    filename = f"ncoet_{report_type}_report.csv"
    return current_app.response_class(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
