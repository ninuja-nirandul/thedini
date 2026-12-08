"""End-to-end smoke checks for the NCoET repository."""

import io
import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, r"C:\Users\ASUS\Desktop\thedini")

from app import create_app, db
from app.models import Assignment, Batch, Course, Lecturer, Mark, Student, Submission, User

app = create_app()
app.config["WTF_CSRF_ENABLED"] = False

failures = []
created_course_ids = []
created_assignment_ids = []
created_user_ids = []
created_submission_ids = []
created_mark_ids = []
created_file_paths = []


def check(client, path, expected=(200, 302), label=None):
    response = client.get(path, follow_redirects=False)
    ok = response.status_code in expected
    detail = "" if ok else response.data[:300].decode("utf-8", errors="replace")
    print(f"{label or path} -> {response.status_code}{' OK' if ok else ' FAILED ' + detail}")
    if not ok:
        failures.append((label or path, response.status_code))
    return response


def require(condition, label, detail=""):
    print(f"{label} -> {'OK' if condition else 'FAILED ' + str(detail)}")
    if not condition:
        failures.append((label, detail))


def set_session(client, role, user_id, username, profile_key=None, profile_id=None):
    with client.session_transaction() as session:
        session.clear()
        session["user_id"] = user_id
        session["username"] = username
        session["role"] = role
        if profile_key and profile_id is not None:
            session[profile_key] = profile_id


with app.app_context():
    admin = User.query.filter_by(username="admin").first()
    lecturer_row = Lecturer.query.first()
    student_row = Student.query.first()
    course_row = Course.query.first()
    batch_row = Batch.query.first()
    assignment_row = Assignment.query.filter_by(status="active", course_id=course_row.id, batch_id=batch_row.id).first()
    submission_row = Submission.query.first()

    other_lecturer = Lecturer.query.filter(Lecturer.id != lecturer_row.id).first()
    other_assignment = Assignment.query.filter_by(lecturer_id=other_lecturer.id).first() if other_lecturer else None

    unmarked_submission = None
    for candidate in Submission.query.all():
        if candidate.assignment.lecturer_id == lecturer_row.id and getattr(candidate, "mark", None) is None:
            unmarked_submission = candidate
            break

    lecturer = {
        "id": lecturer_row.id,
        "user_id": lecturer_row.user_id,
        "username": lecturer_row.user.username,
    }
    student = {
        "id": student_row.id,
        "user_id": student_row.user_id,
        "username": student_row.user.username,
        "public_id": student_row.student_id,
    }
    course = {"id": course_row.id, "code": course_row.course_code}
    batch = {"id": batch_row.id}
    assignment = {"id": assignment_row.id}
    submission = {"id": submission_row.id, "file_path": submission_row.file_path}
    unmarked = (
        {"id": unmarked_submission.id, "assignment_id": unmarked_submission.assignment_id}
        if unmarked_submission
        else None
    )
    other = {"id": other_assignment.id} if other_assignment else None

print("Registered routes:", sorted(str(rule) for rule in app.url_map.iter_rules() if "static" not in str(rule)))
print()

with app.test_client() as client:
    print("-- Public pages --")
    check(client, "/", expected=(302,))
    check(client, "/login")
    check(client, "/register")
    css = check(client, "/static/css/style.css")
    require(len(css.data) > 10000, "Stylesheet served with content", len(css.data))

    print()
    print("-- Registration --")
    response = client.post(
        "/register",
        data={
            "username": "verify_student",
            "email": "verify_student@example.test",
            "password": "verify123",
            "full_name": "Verification Student",
            "role": "student",
        },
    )
    require(
        response.status_code == 302 and "/login" in response.headers.get("Location", ""),
        "Student registration",
        f"{response.status_code} {response.headers.get('Location')}",
    )

    print()
    print("-- Authentication --")
    response = client.post("/login", data={"username": "admin", "password": "wrong"})
    require(b"Invalid username" in response.data, "Invalid login rejected", response.status_code)

    for username, password, expected in [
        ("admin", "123", "/admin/"),
        ("lect1", "lectpass", "/lecturer/"),
        ("student1", "studentpass", "/student/"),
    ]:
        response = client.post("/login", data={"username": username, "password": password})
        require(
            response.status_code == 302
            and expected in response.headers.get("Location", ""),
            f"{username} login redirects to dashboard",
            response.headers.get("Location"),
        )
        dashboard = check(client, expected, label=f"{username} dashboard after login")
        require(
            b"Internal Server Error" not in dashboard.data
            and b"Werkzeug Debugger" not in dashboard.data,
            f"{username} dashboard renders after login",
        )

    response = client.post("/login", data={"username": "admin", "password": "123"})
    require(response.status_code == 302, "Re-login as admin", response.status_code)

    print()
    print("-- Admin pages --")
    for path in [
        "/admin/",
        "/admin/courses",
        "/admin/courses/add",
        f"/admin/courses/{course['id']}/edit",
        "/admin/batches",
        "/admin/batches/add",
        f"/admin/batches/{batch['id']}/edit",
        "/admin/lecturers",
        "/admin/lecturers/add",
        f"/admin/lecturers/{lecturer['id']}/edit",
        "/admin/assign-lecturer",
        "/admin/students",
        "/admin/students/add",
        f"/admin/students/{student['id']}/edit",
        "/admin/assignments",
        "/admin/assignments/add",
        f"/admin/assignments/{assignment['id']}/edit",
        "/admin/submissions",
        "/admin/reports",
        "/admin/reports/export/course",
        "/admin/reports/export/student",
        f"/admin/download/{submission['file_path']}",
    ]:
        check(client, path)

    print()
    print("-- Search and filters --")
    deadline = (datetime.utcnow() + timedelta(days=30)).strftime("%Y-%m-%d")
    for path in [
        f"/admin/assignments?assignment_title=Assignment&course={course['id']}&batch={batch['id']}",
        f"/admin/submissions?student_id={student['public_id']}&course_code={course['code']}",
        f"/admin/submissions?submission_date={datetime.utcnow().strftime('%Y-%m-%d')}&marking_status=pending&overdue=1",
        "/admin/students?student_id=STU_001&student_name=Student",
        "/admin/lecturers?lecturer_id=LECT_001&lecturer_name=Professor",
    ]:
        check(client, path, label=f"Filter {path}")

    print()
    print("-- Admin write operations --")
    response = client.post(
        "/admin/courses/add",
        data={
            "course_code": "TST101",
            "course_name": "Temporary Test Course",
            "description": "Created by smoke test.",
            "credits": "3",
        },
    )
    require(response.status_code == 302, "Add course", response.status_code)
    with app.app_context():
        temp_course = Course.query.filter_by(course_code="TST101").first()
        if temp_course:
            created_course_ids.append(temp_course.id)

    if created_course_ids:
        temp_id = created_course_ids[0]
        response = client.post(
            f"/admin/courses/{temp_id}/edit",
            data={
                "course_code": "TST101",
                "course_name": "Temporary Test Course Edited",
                "description": "Edited by smoke test.",
                "credits": "2",
            },
        )
        require(response.status_code == 302, "Edit course", response.status_code)
        with app.app_context():
            updated = db.session.get(Course, temp_id)
            require(updated.course_name == "Temporary Test Course Edited", "Course edit persisted", updated.course_name)
        response = client.post(f"/admin/courses/{temp_id}/delete")
        require(response.status_code == 302, "Delete course", response.status_code)
        with app.app_context():
            require(db.session.get(Course, temp_id) is None, "Course deletion persisted")

    response = client.post(
        "/admin/assignments/add",
        data={
            "title": "Smoke Test Assignment",
            "description": "Temporary assignment",
            "course": str(course["id"]),
            "batch": str(batch["id"]),
            "lecturer": str(lecturer["id"]),
            "deadline": deadline,
            "file_types": "pdf,doc",
            "max_file_size": "10",
            "status": "active",
        },
    )
    require(response.status_code == 302, "Add assignment", response.status_code)
    with app.app_context():
        temp_assignment = Assignment.query.filter_by(title="Smoke Test Assignment").first()
        if temp_assignment:
            created_assignment_ids.append(temp_assignment.id)

    if created_assignment_ids:
        temp_id = created_assignment_ids[0]
        response = client.post(
            f"/admin/assignments/{temp_id}/edit",
            data={
                "title": "Smoke Test Assignment Edited",
                "description": "Temporary assignment",
                "course": str(course["id"]),
                "batch": str(batch["id"]),
                "lecturer": str(lecturer["id"]),
                "deadline": deadline,
                "file_types": "pdf,doc",
                "max_file_size": "10",
                "status": "active",
            },
        )
        require(response.status_code == 302, "Edit assignment", response.status_code)
        response = client.post(f"/admin/assignments/{temp_id}/toggle")
        require(response.status_code == 302, "Deactivate assignment", response.status_code)
        with app.app_context():
            updated = db.session.get(Assignment, temp_id)
            require(updated.status == "inactive", "Assignment status persisted", updated.status)

    print()
    print("-- Role separation --")
    set_session(client, "student", student["user_id"], student["username"], "student_id", student["id"])
    check(client, "/admin/", expected=(302,), label="Student blocked from admin")

    print()
    print("-- Lecturer pages --")
    set_session(client, "lecturer", lecturer["user_id"], lecturer["username"], "lecturer_id", lecturer["id"])
    for path in [
        "/lecturer/",
        "/lecturer/courses",
        "/lecturer/assignments",
        "/lecturer/assignments/create",
        f"/lecturer/assignments/{assignment['id']}/edit",
        f"/lecturer/assignments/{assignment['id']}/submissions",
        f"/lecturer/assignments/{assignment['id']}/marks.csv",
        f"/lecturer/submissions/{submission['id']}/marks",
        f"/lecturer/download/{submission['file_path']}",
        f"/lecturer/assignments?course={course['id']}&batch={batch['id']}&marking_status=pending",
        f"/lecturer/assignments/{assignment['id']}/submissions?student_id={student['public_id']}&marking_status=pending&overdue=1",
    ]:
        check(client, path)

    if other:
        check(client, f"/lecturer/assignments/{other['id']}/submissions", expected=(404,), label="Lecturer isolated from other assignments")

    if unmarked:
        response = client.post(
            f"/lecturer/submissions/{unmarked['id']}/marks",
            data={"marks": "88", "feedback": "Smoke feedback"},
        )
        require(response.status_code == 302, "Enter marks", response.status_code)
        with app.app_context():
            mark = Mark.query.filter_by(submission_id=unmarked["id"]).first()
            require(mark is not None and mark.marks == 88, "Marks persisted", mark.marks if mark else None)
            if mark:
                created_mark_ids.append(mark.id)
        page = check(
            client,
            f"/lecturer/assignments/{unmarked['assignment_id']}/submissions",
            label="Marks visible in submissions",
        )
        require(b"88" in page.data, "Marks rendered", "88 not found")

    print()
    print("-- Student pages --")
    set_session(client, "student", student["user_id"], student["username"], "student_id", student["id"])
    for path in [
        "/student/",
        "/student/courses",
        f"/student/submit/{assignment['id']}",
        "/student/marks",
        f"/student/download/{submission['file_path']}",
    ]:
        check(client, path)

    bad_upload = client.post(
        f"/student/submit/{assignment['id']}",
        data={"file": (io.BytesIO(b"not allowed"), "smoke_upload.exe")},
        content_type="multipart/form-data",
    )
    require(b"not allowed" in bad_upload.data, "Upload rejects invalid extension", bad_upload.status_code)

    versions = []
    for _ in range(2):
        response = client.post(
            f"/student/submit/{assignment['id']}",
            data={"file": (io.BytesIO(b"%PDF-1.4 smoke upload"), "smoke_upload.pdf")},
            content_type="multipart/form-data",
        )
        require(response.status_code == 302, "Upload/resubmit file", response.status_code)
        with app.app_context():
            latest = (
                Submission.query.filter_by(assignment_id=assignment["id"], student_id=student["id"])
                .order_by(Submission.version.desc())
                .first()
            )
            if latest:
                versions.append(latest.version)
                if latest.id not in created_submission_ids:
                    created_submission_ids.append(latest.id)
                if latest.file_path not in created_file_paths:
                    created_file_paths.append(latest.file_path)

    require(len(versions) == 2 and versions[1] > versions[0], "Resubmission preserves versions", versions)
    if created_file_paths:
        check(client, f"/student/download/{created_file_paths[-1]}", label="Download uploaded version")

with app.app_context():
    for mark_id in created_mark_ids:
        mark = db.session.get(Mark, mark_id)
        if mark:
            db.session.delete(mark)
    for submission_id in created_submission_ids:
        submission = db.session.get(Submission, submission_id)
        if submission:
            db.session.delete(submission)
    for assignment_id in created_assignment_ids:
        assignment = db.session.get(Assignment, assignment_id)
        if assignment:
            db.session.delete(assignment)
    for course_id in created_course_ids:
        course = db.session.get(Course, course_id)
        if course:
            db.session.delete(course)
    for user in User.query.filter_by(username="verify_student").all():
        Student.query.filter_by(user_id=user.id).delete()
        db.session.delete(user)
    db.session.commit()

    for relative_path in created_file_paths:
        target = os.path.join(app.config["UPLOAD_FOLDER"], *relative_path.split("/"))
        if os.path.exists(target):
            os.remove(target)

print()
if failures:
    print(f"FAILED: {len(failures)} check(s): {failures}")
    sys.exit(1)
print("All smoke checks passed!")
