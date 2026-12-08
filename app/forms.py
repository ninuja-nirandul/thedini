import re

from flask_wtf import FlaskForm
from wtforms import (
    StringField,
    PasswordField,
    TextAreaField,
    SelectField,
    IntegerField,
    FileField,
    SubmitField,
)
from wtforms.validators import DataRequired, Length, Optional, NumberRange, ValidationError

EMAIL_PATTERN = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def validate_email_address(form, field):
    """Simple email check that does not require the optional email-validator package."""
    if field.data and not EMAIL_PATTERN.match(field.data.strip()):
        raise ValidationError("Please enter a valid email address.")


def allowed_file(filename, allowed_extensions):
    """Check whether a filename has an allowed extension."""
    if not filename or "." not in filename:
        return False
    extension = filename.rsplit(".", 1)[1].lower()
    return extension in allowed_extensions


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(max=80)])
    password = PasswordField("Password", validators=[DataRequired()])
    submit = SubmitField("Login")


class RegisterForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=80)])
    email = StringField("Email", validators=[DataRequired(), validate_email_address, Length(max=120)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6, max=128)])
    full_name = StringField("Full Name", validators=[DataRequired(), Length(max=120)])
    role = SelectField(
        "Role",
        choices=[("student", "Student"), ("lecturer", "Lecturer")],
        validators=[DataRequired()],
    )
    submit = SubmitField("Register")


class CourseForm(FlaskForm):
    course_code = StringField("Course Code", validators=[DataRequired(), Length(max=20)])
    course_name = StringField("Course Name", validators=[DataRequired(), Length(max=120)])
    description = TextAreaField("Description", validators=[Optional()])
    credits = IntegerField("Credits", validators=[Optional(), NumberRange(min=1, max=6)])
    submit = SubmitField("Save Course")


class BatchForm(FlaskForm):
    batch_name = StringField("Batch Name", validators=[DataRequired(), Length(max=50)])
    description = TextAreaField("Description", validators=[Optional()])
    start_year = IntegerField("Start Year", validators=[Optional(), NumberRange(min=1900, max=2100)])
    end_year = IntegerField("End Year", validators=[Optional(), NumberRange(min=1900, max=2100)])
    submit = SubmitField("Save Batch")


class AssignmentForm(FlaskForm):
    title = StringField("Assignment Title", validators=[DataRequired(), Length(max=120)])
    description = TextAreaField("Description", validators=[Optional()])
    course = SelectField("Course", validators=[DataRequired()])
    batch = SelectField("Batch", validators=[Optional()])
    lecturer = SelectField("Lecturer", validators=[DataRequired()])
    deadline = StringField("Deadline (YYYY-MM-DD)", validators=[DataRequired(), Length(max=10)])
    file_types = StringField(
        "Allowed File Types (comma separated)",
        validators=[DataRequired(), Length(max=200)],
    )
    max_file_size = IntegerField(
        "Max File Size (MB)", validators=[DataRequired(), NumberRange(min=1, max=100)]
    )
    status = SelectField(
        "Status",
        choices=[("active", "Active"), ("inactive", "Inactive")],
        validators=[DataRequired()],
    )
    submit = SubmitField("Save Assignment")


class StudentForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=80)])
    email = StringField("Email", validators=[DataRequired(), validate_email_address, Length(max=120)])
    student_id = StringField("Student ID", validators=[DataRequired(), Length(max=20)])
    full_name = StringField("Full Name", validators=[DataRequired(), Length(max=120)])
    batch = SelectField("Batch", validators=[Optional()])
    password = PasswordField(
        "Password (leave blank when editing)", validators=[Optional(), Length(min=6, max=128)]
    )
    submit = SubmitField("Save Student")


class LecturerForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(min=3, max=80)])
    email = StringField("Email", validators=[DataRequired(), validate_email_address, Length(max=120)])
    lecturer_id = StringField("Lecturer ID", validators=[DataRequired(), Length(max=20)])
    full_name = StringField("Full Name", validators=[DataRequired(), Length(max=120)])
    department = StringField("Department", validators=[Optional(), Length(max=100)])
    password = PasswordField(
        "Password (leave blank when editing)", validators=[Optional(), Length(min=6, max=128)]
    )
    submit = SubmitField("Save Lecturer")


class StudentSearchForm(FlaskForm):
    student_id = StringField("Student ID", validators=[Optional(), Length(max=20)])
    student_name = StringField("Student Name", validators=[Optional(), Length(max=120)])
    course = SelectField("Course", validators=[Optional()])
    batch = SelectField("Batch", validators=[Optional()])
    submit = SubmitField("Search")


class LecturerSearchForm(FlaskForm):
    lecturer_id = StringField("Lecturer ID", validators=[Optional(), Length(max=20)])
    lecturer_name = StringField("Lecturer Name", validators=[Optional(), Length(max=120)])
    course = SelectField("Course", validators=[Optional()])
    submit = SubmitField("Search")


class AssignmentSearchForm(FlaskForm):
    assignment_title = StringField("Assignment Title", validators=[Optional(), Length(max=120)])
    course = SelectField("Course", validators=[Optional()])
    batch = SelectField("Batch", validators=[Optional()])
    marking_status = SelectField(
        "Marking Status",
        choices=[
            ("", "All"),
            ("pending", "Pending marking"),
            ("partial", "Partially marked"),
            ("marked", "Fully marked"),
        ],
        validators=[Optional()],
    )
    submit = SubmitField("Search")


class SubmissionSearchForm(FlaskForm):
    student_id = StringField("Student ID", validators=[Optional(), Length(max=20)])
    course_code = StringField("Course Code", validators=[Optional(), Length(max=20)])
    submission_date = StringField("Submission Date (YYYY-MM-DD)", validators=[Optional(), Length(max=10)])
    marking_status = SelectField(
        "Marking Status",
        choices=[("", "All"), ("pending", "Ungraded"), ("marked", "Marked")],
        validators=[Optional()],
    )
    overdue = SelectField(
        "Overdue",
        choices=[("", "All"), ("1", "Overdue only"), ("0", "On time only")],
        validators=[Optional()],
    )
    submit = SubmitField("Search")


class SubmissionForm(FlaskForm):
    file = FileField("Assignment File", validators=[DataRequired()])
    submit = SubmitField("Upload Submission")


class MarkEntryForm(FlaskForm):
    marks = IntegerField("Marks Obtained", validators=[DataRequired(), NumberRange(min=0, max=100)])
    feedback = TextAreaField("Lecturer Feedback", validators=[Optional()])
    submit = SubmitField("Save Marks")


class CourseBatchForm(FlaskForm):
    lecturer = SelectField("Lecturer", validators=[DataRequired()])
    course = SelectField("Course", validators=[DataRequired()])
    batch = SelectField("Batch", validators=[Optional()])
    submit = SubmitField("Assign Lecturer")
