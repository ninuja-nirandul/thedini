import os
import sqlite3

db_path = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "app",
    "instance",
    "database.db",
)
print("Database path:", db_path)
print("Database exists:", os.path.exists(db_path))

if os.path.exists(db_path):
    conn = sqlite3.connect(db_path)
    tables = [
        row[0]
        for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    ]
    print("Tables:", tables)
    for table in [
        "users",
        "students",
        "lecturers",
        "courses",
        "batches",
        "lecturer_courses",
        "assignments",
        "submissions",
        "marks",
    ]:
        if table in tables:
            print(" ", table, conn.execute("SELECT COUNT(*) FROM " + table).fetchone()[0])
    conn.close()
