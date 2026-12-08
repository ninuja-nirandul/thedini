"""Small presentation and file-storage helpers shared by the role blueprints."""

import os
import re
import uuid
from datetime import datetime
from pathlib import PurePosixPath
from typing import Iterable

from werkzeug.utils import secure_filename

from .models import Batch


def format_date(value, fallback="N/A"):
    return value.strftime("%Y-%m-%d") if value else fallback


def format_datetime(value, fallback="N/A"):
    return value.strftime("%Y-%m-%d %H:%M") if value else fallback


def deadline_remaining(deadline):
    """Return a short human-readable countdown, or 'Overdue'."""
    if not deadline:
        return ""
    delta = deadline - datetime.utcnow()
    total_seconds = int(delta.total_seconds())
    if total_seconds < 0:
        return "Overdue"
    days, remainder = divmod(total_seconds, 86400)
    hours, remainder = divmod(remainder, 3600)
    minutes, _ = divmod(remainder, 60)
    if days:
        return f"{days}d {hours}h"
    if hours:
        return f"{hours}h {minutes}m"
    return f"{minutes}m"


def batch_name_for(batch_id):
    if not batch_id:
        return None
    batch = Batch.query.get(batch_id)
    return batch.batch_name if batch else None


def flatten_assignment(assignment):
    """Return a template-friendly dictionary for an Assignment ORM object."""
    course = assignment.course_rel
    lecturer = assignment.lecturer_rel
    submissions = list(assignment.submissions or [])
    marked_count = sum(1 for submission in submissions if getattr(submission, "mark", None))

    return {
        "id": assignment.id,
        "title": assignment.title,
        "assignment_title": assignment.title,
        "description": assignment.description or "",
        "course_code": course.course_code if course else "—",
        "course_name": course.course_name if course else "Unknown course",
        "batch_name": batch_name_for(assignment.batch_id),
        "lecturer_name": lecturer.full_name if lecturer else "—",
        "deadline": format_date(assignment.deadline),
        "deadline_dt": assignment.deadline,
        "file_types": assignment.file_types or "pdf,doc,docx,zip,jpg,png",
        "max_file_size": assignment.max_file_size or 50,
        "max_marks": 100,
        "status": assignment.status or "active",
        "total_submissions": len(submissions),
        "submission_count": len(submissions),
        "marked_count": marked_count,
        "pending_count": len(submissions) - marked_count,
        "is_overdue": bool(assignment.deadline and assignment.deadline < datetime.utcnow()),
    }


def flatten_submission(submission):
    """Return a template-friendly dictionary for a Submission ORM object."""
    assignment = submission.assignment
    course = assignment.course_rel if assignment else None
    student = submission.student
    mark = getattr(submission, "mark", None)

    return {
        "id": submission.id,
        "assignment_id": submission.assignment_id,
        "title": assignment.title if assignment else "—",
        "assignment_title": assignment.title if assignment else "—",
        "course_code": course.course_code if course else "—",
        "course_name": course.course_name if course else "—",
        "full_name": student.full_name if student else "Unknown student",
        "student_id": student.student_id if student else "—",
        "submission_date": submission.submission_date,
        "submission_date_text": format_date(submission.submission_date),
        "is_late": bool(submission.is_late),
        "version": submission.version or 1,
        "file_path": submission.file_path,
        "original_filename": submission.original_filename,
        "current_marks": mark.marks if mark else None,
        "current_feedback": mark.feedback if mark else None,
        "mark": mark,
        "marked_at": mark.marked_at if mark else None,
    }


def flatten_mark(mark):
    """Return a template-friendly dictionary for a Mark ORM object."""
    submission = mark.submission
    assignment = submission.assignment if submission else None
    course = assignment.course_rel if assignment else None

    return {
        "id": mark.id,
        "submission_id": mark.submission_id,
        "assignment_title": assignment.title if assignment else "—",
        "course_code": course.course_code if course else "—",
        "course_name": course.course_name if course else "—",
        "marks": mark.marks,
        "max_marks": mark.max_marks or 100,
        "feedback": mark.feedback or "",
        "marked_at": mark.marked_at,
        "marked_at_text": format_date(mark.marked_at),
    }


def allowed_extensions(value):
    """Parse an Assignment.file_types string into a lowercase set."""
    if not value:
        return set()
    return {
        part.strip().lower().lstrip(".")
        for part in re.split(r"[,\s]+", value)
        if part.strip()
    }


def safe_relative_path(value):
    """Convert a stored relative path to a safe POSIX path for downloads."""
    if not value:
        return None
    normalized = str(value).replace("\\", "/")
    parts = PurePosixPath(normalized).parts
    if not parts or any(part in ("..", "/") for part in parts):
        return None
    cleaned = [secure_filename(part) for part in parts]
    if not all(cleaned) or any(part.startswith(".") and part not in (".",) for part in cleaned):
        return None
    return "/".join(cleaned)


def make_upload_path(course_code, batch_name, student_public_id, version, filename):
    """Build an organised, collision-resistant relative upload path."""
    original = secure_filename(filename or "submission")
    name, extension = os.path.splitext(original)
    unique = uuid.uuid4().hex[:10]
    safe_course = secure_filename(course_code or "general") or "general"
    safe_batch = secure_filename(batch_name or "all-batches") or "all-batches"
    safe_student = secure_filename(student_public_id or "student") or "student"
    safe_name = secure_filename(name) or "submission"
    safe_extension = secure_filename(extension.lstrip(".")) if extension else ""
    new_filename = f"{unique}_{safe_student}_v{version}_{safe_name}"
    if safe_extension:
        new_filename += f".{safe_extension}"
    return "/".join([safe_course, safe_batch, safe_student, new_filename])


def ensure_upload_dir(upload_folder, relative_path):
    """Create the parent directory for a relative upload path."""
    target = os.path.join(upload_folder, *relative_path.split("/"))
    os.makedirs(os.path.dirname(target), exist_ok=True)
    return target
