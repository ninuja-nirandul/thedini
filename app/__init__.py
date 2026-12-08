import os
from datetime import datetime
from flask import Flask
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY') or 'ncoet_flask_dev_2026'
    app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(
        os.path.dirname(os.path.abspath(__file__)), 
        'instance', 'database.db'
    )
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static', 'uploads')
    app.config['ALLOWED_EXTENSIONS'] = {'pdf', 'doc', 'docx', 'zip', 'jpg', 'jpeg', 'png'}
    app.config['MAX_CONTENT_LENGTH'] = 50 * 1024 * 1024  # 50MB
    
    # Ensure directories exist
    os.makedirs(app.instance_path, exist_ok=True)
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
    
    # Initialize extensions
    db.init_app(app)
    
    # Import and register models
    from .models import User, Student, Lecturer, Course, Batch, LecturerCourse, Assignment, Submission, Mark
    
    # Create database tables
    with app.app_context():
        db.create_all()
        # Create initial admin user
        from .models import User
        admin_username = 'admin'
        existing = User.query.filter_by(username=admin_username).first()
        if not existing:
            admin_user = User(
                username=admin_username,
                email='admin@ncoet.ac.lk',
                role='admin'
            )
            admin_user.set_password('123')
            db.session.add(admin_user)
            db.session.commit()
            app.logger.info('Initial admin user created: admin / 123')
    
    # Register blueprints
    from .auth import auth_bp
    from .admin.admin_routes import admin_bp
    from .lecturer.lecturer_routes import lecturer_bp
    from .student.student_routes import student_bp
    
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp, url_prefix='/admin')
    app.register_blueprint(lecturer_bp, url_prefix='/lecturer')
    app.register_blueprint(student_bp, url_prefix='/student')
    
    return app