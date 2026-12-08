# PROJECT CHECKLIST - Student Practicum & Assignment Repository

Legend: `[x]` implemented and smoke-tested, `[!]` implemented but partial/unverified, `[ ]` not implemented.

Last verified: 2026-11-27 with `python test_server.py` (all checks passed, including real form login and dashboard rendering for admin, lecturer and student) and manual browser checks of the login page and all three dashboards.

## A. Student submission portal
- [x] Student login with role-based access control.
- [x] Assignment list filtered to the student's batch (plus batch-independent assignments).
- [x] File upload with extension validation from the assignment's `file_types` setting.
- [x] Upload size validation using both app config and the assignment's `max_file_size`.
- [x] Resubmission support with incrementing version numbers.
- [x] Previous versions preserved; latest version is shown for download.
- [x] Submission history with assignment, course, date, version, marks and feedback.
- [x] Deadline countdown shown server-side and refreshed by vanilla JavaScript.
- [x] Late submissions flagged with `is_late`.

## B. Lecturer marking workflow
- [x] Lecturer dashboard showing assigned courses, assignments, pending and completed marking.
- [x] Assignment create, edit and activate/deactivate routes.
- [x] Lecturer-only assignment access enforced by ownership checks.
- [x] Submission filtering by student ID, course code, submission date, marking status and overdue state.
- [x] Submission file download restricted to the lecturer's own assignments.
- [x] Marks (0-100) and written feedback saved and editable.
- [x] Pending/completed counts displayed on the submissions page.
- [x] CSV marksheet export per assignment.

## C. Admin management
- [x] Admin dashboard with students, lecturers, courses, batches, assignments, submissions, pending, marked and late statistics.
- [x] Course add, edit, delete.
- [x] Batch add, edit, delete.
- [x] Student add, edit, delete.
- [x] Lecturer add, edit, delete.
- [x] Lecturer-to-course/batch assignment.
- [x] Assignment add, edit, activate/deactivate.
- [x] All-submissions view with filters.
- [x] Submission file download.
- [x] Course-based and student-based report pages.
- [x] CSV report export.

## D. Search and filtering
- [x] Search by student ID.
- [x] Search by course code.
- [x] Filter by submission date (YYYY-MM-DD).
- [x] Filter by marking status (pending/marked, plus assignment partial/complete).
- [x] Filter overdue submissions.
- [x] Filter ungraded submissions.
- [!] Advanced combinations of every filter were smoke-tested at route level, but not exhaustively tested with all data permutations.

## E. Repository and storage
- [x] Centralised upload folder configured at `app/static/uploads/`.
- [x] Files organised by course/batch/student in generated relative paths.
- [x] Safe generated filenames using `secure_filename` and UUID prefixes.
- [x] No overwrite: UUID prefix plus version number in every filename.
- [x] Version history retained in the `submissions` table with a unique `(assignment, student, version)` constraint.
- [!] Old files are not deleted when database records are deleted.

## F. Reports and export
- [x] Course-based report view.
- [x] Student-based report view.
- [x] CSV export for course and student reports.
- [x] CSV marksheet export per assignment.
- [ ] Excel (`.xlsx`) export.
- [ ] PDF report generation.

## G. Interface
- [x] Role-based navigation rendered from the session.
- [x] Student dashboard designed around deadlines, submission history and marks.
- [x] Lecturer dashboard designed around assignments and marking workload.
- [x] Admin dashboard designed around repository-wide statistics and management.
- [x] Palette uses mint `#DDF5ED`, navy `#142D4E`, dark mint `#167D70`, white `#FFFFFF`, background `#F5F8F7`, text `#263445`, muted `#738096`.
- [x] Clean academic styling in `app/static/css/style.css`.
- [x] Responsive CSS media queries included.
- [x] No emoji used for primary navigation.
- [x] Vanilla JavaScript enhancement in `app/static/js/app.js`.
- [!] Responsive layout has not been visually checked on a physical tablet/phone.

## H. Technical requirements
- [x] Flask application factory (`app/__init__.py`).
- [x] Blueprint separation: auth, admin, lecturer, student.
- [x] SQLAlchemy ORM models for users, students, lecturers, courses, batches, lecturer-course links, assignments, submissions and marks.
- [x] SQLite database at `app/instance/database.db`.
- [x] Three-layer structure: templates, routes/forms, models/database.
- [x] Local development entry point (`run.py`).
- [x] Session-based authentication and role checks on every protected route.
- [x] Salted SHA-256 password hashing (initial admin password is `123`).
- [x] CSRF protection enabled for normal browser use (disabled only inside `test_server.py`).
- [x] `seed.py` is idempotent.

## I. Sample data
Verified after `python seed.py`:
- [x] 1 administrator (`admin` / `123`, hashed).
- [x] 2 lecturers (`lect1`, `lect2`).
- [x] 10 students (`student1` - `student10`).
- [x] 3 courses (`IT101`, `IT201`, `IT301`).
- [x] 2 batches (`Batch A`, `Batch B`).
- [x] 5 assignments (4 active, 1 inactive).
- [x] 15 submissions across 3 assignments.
- [x] 8 marked submissions with sample marks and feedback.
- [x] 6 lecturer-course assignments.

## J. Security notes and remaining work
- [x] Passwords are never stored in plain text.
- [x] Role mismatches redirect away from protected dashboards.
- [x] Lecturer cannot open another lecturer's assignment/submission routes.
- [x] Student can only download their own submissions.
- [x] Download paths are sanitised before `send_from_directory`.
- [ ] Email notifications.
- [ ] Session timeout/idle expiry.
- [ ] In-browser file preview.
- [ ] PDF/Excel report output.
- [ ] Production-grade secret key configuration (development key is currently hard-coded).

## K. Verification command
Run `python test_server.py` from `C:\Users\ASUS\Desktop\thedini`.

The suite checks public pages, login, registration, admin CRUD, filters, role isolation, lecturer marking and isolation, student upload/resubmission and all role dashboards/downloads. It cleans up temporary records and files it creates.
