"""Idempotent sample-data seed for the NCoET repository."""

import os
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app, db
from app.helpers import make_upload_path, ensure_upload_dir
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
from app.models import hash_password

app = create_app()


def get_or_create(model, defaults=None, **filters):
    instance = model.query.filter_by(**filters).first()
    if instance:
        return instance, False
    values = dict(filters)
    values.update(defaults or {})
    instance = model(**values)
    db.session.add(instance)
    db.session.flush()
    return instance, True


def ensure_sample_file(relative_path, text):
    target = ensure_upload_dir(app.config["UPLOAD_FOLDER"], relative_path)
    if not os.path.exists(target):
        with open(target, "w", encoding="utf-8") as handle:
            handle.write(text)
    return target


with app.app_context():
    now = datetime.utcnow()

    admin, _ = get_or_create(
        User,
        username="admin",
        defaults={
            "email": "admin@ncoet.ac.lk",
            "password_hash": hash_password("123"),
            "role": "admin",
            "is_active": True,
        },
    )
    if not admin.check_password("123"):
        admin.set_password("123")

    courses = []
    for code, name, description in [
        ("IT101", "Introduction to Programming", "Programming fundamentals and problem solving."),
        ("IT201", "Database Systems", "Relational database design and SQL."),
        ("IT301", "Web Development", "Front-end and back-end web application development."),
    ]:
        course, _ = get_or_create(
            Course,
            course_code=code,
            defaults={"course_name": name, "description": description, "credits": 3},
        )
        courses.append(course)

    batches = []
    for name, description, start, end in [
        ("Batch A", "2023 intake", 2023, 2026),
        ("Batch B", "2024 intake", 2024, 2027),
    ]:
        batch, _ = get_or_create(
            Batch,
            batch_name=name,
            defaults={"description": description, "start_year": start, "end_year": end},
        )
        batches.append(batch)

    lecturers = []
    for index, (username, public_id, full_name) in enumerate(
        [
            ("lect1", "LECT_001", "Professor Chamara-M"),
            ("lect2", "LECT_002", "Professor Kumari-M"),
        ]
    ):
        user, _ = get_or_create(
            User,
            username=username,
            defaults={
                "email": f"{username}@ncoet.ac.lk",
                "password_hash": hash_password("lectpass"),
                "role": "lecturer",
                "is_active": True,
            },
        )
        if not user.check_password("lectpass"):
            user.set_password("lectpass")
        lecturer, _ = get_or_create(
            Lecturer,
            lecturer_id=public_id,
            defaults={
                "user_id": user.id,
                "full_name": full_name,
                "department": "Information Technology",
            },
        )
        lecturers.append(lecturer)

    for lecturer in lecturers:
        for course in courses:
            get_or_create(
                LecturerCourse,
                lecturer_id=lecturer.id,
                course_id=course.id,
                defaults={"batch_id": batches[0].id},
            )

    students = []
    for index in range(1, 11):
        username = f"student{index}"
        public_id = f"STU_{index:03d}"
        user, _ = get_or_create(
            User,
            username=username,
            defaults={
                "email": f"{username}@ncoet.ac.lk",
                "password_hash": hash_password("studentpass"),
                "role": "student",
                "is_active": True,
            },
        )
        if not user.check_password("studentpass"):
            user.set_password("studentpass")
        student, _ = get_or_create(
            Student,
            student_id=public_id,
            defaults={
                "user_id": user.id,
                "full_name": f"Student {index:03d}",
                "batch": batches[0].batch_name,
            },
        )
        students.append(student)

    assignment_specs = [
        ("Assignment 1 - Programming Basics", courses[0], batches[0], lecturers[0], now - timedelta(days=2), "active"),
        ("Assignment 2 - SQL Queries", courses[1], batches[0], lecturers[1], now + timedelta(days=4), "active"),
        ("Assignment 3 - Web Forms", courses[2], batches[0], lecturers[0], now + timedelta(days=7), "active"),
        ("Assignment 4 - Data Structures", courses[0], batches[1], lecturers[1], now + timedelta(days=10), "active"),
        ("Assignment 5 - REST API", courses[2], batches[1], lecturers[0], now + timedelta(days=14), "inactive"),
    ]
    assignments = []
    for title, course, batch, lecturer, deadline, status in assignment_specs:
        assignment, _ = get_or_create(
            Assignment,
            title=title,
            defaults={
                "description": f"Coursework for {course.course_name}.",
                "course_id": course.id,
                "batch_id": batch.id,
                "lecturer_id": lecturer.id,
                "deadline": deadline,
                "file_types": "pdf,doc,docx,zip,jpg,png",
                "max_file_size": 50,
                "status": status,
            },
        )
        assignments.append(assignment)

    for assignment in assignments[:3]:
        for student in students[:5]:
            existing = Submission.query.filter_by(
                assignment_id=assignment.id, student_id=student.id
            ).first()
            if existing:
                continue
            relative_path = make_upload_path(
                assignment.course_rel.course_code,
                batches[0].batch_name,
                student.student_id,
                1,
                f"{student.student_id}_sample.pdf",
            )
            ensure_sample_file(relative_path, "NCoET sample submission\n")
            db.session.add(
                Submission(
                    assignment_id=assignment.id,
                    student_id=student.id,
                    file_path=relative_path,
                    original_filename=f"{student.student_id}_sample.pdf",
                    file_size=25,
                    submission_date=now - timedelta(days=1),
                    is_late=assignment.deadline < now - timedelta(days=1),
                    version=1,
                )
            )
    db.session.flush()

    submissions = Submission.query.order_by(Submission.id).all()
    for index, submission in enumerate(submissions[:8]):
        if getattr(submission, "mark", None):
            continue
        db.session.add(
            Mark(
                submission_id=submission.id,
                lecturer_id=lecturers[index % len(lecturers)].id,
                marks=[72, 85, 64, 91, 78, 55, 88, 70][index],
                max_marks=100,
                feedback="Sample feedback: clear structure and good effort." if index % 2 == 0 else "Sample feedback: review the marking rubric.",
            )
        )

    db.session.commit()

    counts = {
        "users": User.query.count(),
        "students": Student.query.count(),
        "lecturers": Lecturer.query.count(),
        "courses": Course.query.count(),
        "batches": Batch.query.count(),
        "lecturer_courses": LecturerCourse.query.count(),
        "assignments": Assignment.query.count(),
        "submissions": Submission.query.count(),
        "marks": Mark.query.count(),
    }
    print("Sample data ready:", counts)
