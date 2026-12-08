from . import db as _db
from datetime import datetime
import hashlib


# Password hashing helper
def hash_password(password, salt='ncoet_salt_2026'):
    return hashlib.sha256((salt + password).encode('utf-8')).hexdigest()


def verify_password(stored_hash, password, salt='ncoet_salt_2026'):
    return stored_hash == hashlib.sha256((salt + password).encode('utf-8')).hexdigest()


# Model classes
class User(_db.Model):
    __tablename__ = 'users'
    
    id = _db.Column(_db.Integer, primary_key=True)
    username = _db.Column(_db.String(80), unique=True, nullable=False)
    email = _db.Column(_db.String(120), unique=True, nullable=False)
    password_hash = _db.Column(_db.String(128), nullable=False)
    role = _db.Column(_db.String(20), nullable=False, default='student')
    created_at = _db.Column(_db.DateTime, default=datetime.utcnow)
    is_active = _db.Column(_db.Boolean, default=True)
    
    def set_password(self, password):
        self.password_hash = hash_password(password)
    
    def check_password(self, password):
        return verify_password(self.password_hash, password)
    
    def __repr__(self):
        return f'<User {self.username}>'


class Student(_db.Model):
    __tablename__ = 'students'
    
    id = _db.Column(_db.Integer, primary_key=True)
    user_id = _db.Column(_db.Integer, _db.ForeignKey('users.id'), unique=True, nullable=False)
    student_id = _db.Column(_db.String(20), unique=True, nullable=False)
    full_name = _db.Column(_db.String(120), nullable=False)
    batch = _db.Column(_db.String(50))
    enrolled_at = _db.Column(_db.DateTime, default=datetime.utcnow)
    
    user = _db.relationship(
        'User',
        backref=_db.backref('student', uselist=False),
        uselist=False,
    )
    
    def __repr__(self):
        return f'<Student {self.full_name}>'


class Lecturer(_db.Model):
    __tablename__ = 'lecturers'
    
    id = _db.Column(_db.Integer, primary_key=True)
    user_id = _db.Column(_db.Integer, _db.ForeignKey('users.id'), unique=True, nullable=False)
    lecturer_id = _db.Column(_db.String(20), unique=True, nullable=False)
    full_name = _db.Column(_db.String(120), nullable=False)
    department = _db.Column(_db.String(100))
    hired_at = _db.Column(_db.DateTime, default=datetime.utcnow)
    
    user = _db.relationship(
        'User',
        backref=_db.backref('lecturer', uselist=False),
        uselist=False,
    )
    
    def __repr__(self):
        return f'<Lecturer {self.full_name}>'


class Course(_db.Model):
    __tablename__ = 'courses'
    
    id = _db.Column(_db.Integer, primary_key=True)
    course_code = _db.Column(_db.String(20), unique=True, nullable=False)
    course_name = _db.Column(_db.String(120), nullable=False)
    description = _db.Column(_db.Text)
    credits = _db.Column(_db.Integer, default=3)
    created_at = _db.Column(_db.DateTime, default=datetime.utcnow)
    
    # Use back_populates to avoid naming conflicts
    assignments = _db.relationship('Assignment', back_populates='course_rel', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Course {self.course_code}>'


class Batch(_db.Model):
    __tablename__ = 'batches'
    
    id = _db.Column(_db.Integer, primary_key=True)
    batch_name = _db.Column(_db.String(50), unique=True, nullable=False)
    description = _db.Column(_db.Text)
    start_year = _db.Column(_db.Integer)
    end_year = _db.Column(_db.Integer)
    created_at = _db.Column(_db.DateTime, default=datetime.utcnow)
    
    lecturer_courses = _db.relationship('LecturerCourse', backref='batch', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Batch {self.batch_name}>'


class LecturerCourse(_db.Model):
    __tablename__ = 'lecturer_courses'
    
    id = _db.Column(_db.Integer, primary_key=True)
    lecturer_id = _db.Column(_db.Integer, _db.ForeignKey('lecturers.id'), nullable=False)
    course_id = _db.Column(_db.Integer, _db.ForeignKey('courses.id'), nullable=False)
    batch_id = _db.Column(_db.Integer, _db.ForeignKey('batches.id'))
    assigned_at = _db.Column(_db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (_db.UniqueConstraint('lecturer_id', 'course_id', name='lecturer_course_uc'),)
    
    lecturer = _db.relationship('Lecturer', backref='lect_courses', uselist=False)
    course = _db.relationship('Course', backref='course_lec', uselist=False)
    
    def __repr__(self):
        return f'<LecturerCourse {self.lecturer_id}->{self.course_id}>'


class Assignment(_db.Model):
    __tablename__ = 'assignments'
    
    id = _db.Column(_db.Integer, primary_key=True)
    title = _db.Column(_db.String(120), nullable=False)
    description = _db.Column(_db.Text)
    course_id = _db.Column(_db.Integer, _db.ForeignKey('courses.id'), nullable=False)
    batch_id = _db.Column(_db.Integer, _db.ForeignKey('batches.id'))
    lecturer_id = _db.Column(_db.Integer, _db.ForeignKey('lecturers.id'), nullable=False)
    created_date = _db.Column(_db.DateTime, default=datetime.utcnow)
    deadline = _db.Column(_db.DateTime, nullable=False)
    file_types = _db.Column(_db.String(50), default='pdf,doc,docx,zip,jpg,png')
    max_file_size = _db.Column(_db.Integer, default=50)  # in MB
    status = _db.Column(_db.String(20), default='active')
    
    # Use back_populates with course_rel on Course side
    course_rel = _db.relationship('Course', back_populates='assignments', uselist=False)
    lecturer_rel = _db.relationship('Lecturer', backref='assignments_lec', uselist=False)
    submissions = _db.relationship('Submission', backref='assignment', cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Assignment {self.title}>'


class Submission(_db.Model):
    __tablename__ = 'submissions'
    
    id = _db.Column(_db.Integer, primary_key=True)
    assignment_id = _db.Column(_db.Integer, _db.ForeignKey('assignments.id'), nullable=False)
    student_id = _db.Column(_db.Integer, _db.ForeignKey('students.id'), nullable=False)
    file_path = _db.Column(_db.String(200), nullable=False)
    original_filename = _db.Column(_db.String(120), nullable=False)
    file_size = _db.Column(_db.Integer)  # in bytes
    submission_date = _db.Column(_db.DateTime, default=datetime.utcnow)
    is_late = _db.Column(_db.Boolean, default=False)
    version = _db.Column(_db.Integer, default=1)
    
    student = _db.relationship('Student', backref='submissions', uselist=False)
    
    __table_args__ = (
        _db.UniqueConstraint('assignment_id', 'student_id', 'version', name='submission_version_uc'),
    )
    
    def __repr__(self):
        return f'<Submission {self.id}>'


class Mark(_db.Model):
    __tablename__ = 'marks'
    
    id = _db.Column(_db.Integer, primary_key=True)
    submission_id = _db.Column(_db.Integer, _db.ForeignKey('submissions.id'), nullable=False, unique=True)
    lecturer_id = _db.Column(_db.Integer, _db.ForeignKey('lecturers.id'), nullable=False)
    marks = _db.Column(_db.Integer, default=0)
    max_marks = _db.Column(_db.Integer, default=100)
    feedback = _db.Column(_db.Text)
    marked_at = _db.Column(_db.DateTime, default=datetime.utcnow)
    
    submission = _db.relationship(
        'Submission',
        backref=_db.backref('mark', uselist=False),
        uselist=False,
    )
    lecturer = _db.relationship('Lecturer', backref='marks', uselist=False)
    
    def __repr__(self):
        return f'<Mark {self.submission_id}>'