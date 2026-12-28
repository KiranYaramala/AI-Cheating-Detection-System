
import sqlite3

from pathlib import Path
from datetime import datetime
from contextlib import contextmanager


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "exam_monitor.db"


@contextmanager
def get_connection():

    connection = sqlite3.connect(
        DB_PATH,
        timeout=10
    )

    connection.row_factory = sqlite3.Row

    connection.execute(
        "PRAGMA foreign_keys = ON"
    )

    try:

        yield connection
        connection.commit()

    except Exception:

        connection.rollback()
        raise

    finally:

        connection.close()


def initialize_database():

    with get_connection() as connection:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS exam_sessions (

                session_id TEXT PRIMARY KEY,
                student_name TEXT NOT NULL,
                registration_number TEXT NOT NULL,
                exam_name TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT,
                duration_seconds REAL DEFAULT 0,
                total_warnings INTEGER DEFAULT 0,
                status TEXT DEFAULT 'Running'

            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS warnings (

                warning_id INTEGER PRIMARY KEY
                    AUTOINCREMENT,

                session_id TEXT NOT NULL,
                event_name TEXT NOT NULL,
                event_time TEXT NOT NULL,
                duration_seconds REAL NOT NULL,
                warning_number INTEGER NOT NULL,

                FOREIGN KEY (session_id)
                REFERENCES exam_sessions(session_id)

            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_warning_session

            ON warnings(session_id)
        """)

    print("Database initialized successfully")


def start_session(
    session_id,
    student_name,
    registration_number,
    exam_name
):

    start_time = datetime.now().isoformat(
        timespec="seconds"
    )

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO exam_sessions (

                session_id,
                student_name,
                registration_number,
                exam_name,
                start_time,
                status

            )

            VALUES (?, ?, ?, ?, ?, ?)

        """, (

            session_id,
            student_name,
            registration_number,
            exam_name,
            start_time,
            "Running"

        ))

    print("Exam session saved")


def save_warning(
    session_id,
    event_name,
    duration,
    warning_number
):

    event_time = datetime.now().isoformat(
        timespec="seconds"
    )

    with get_connection() as connection:

        connection.execute("""
            INSERT INTO warnings (

                session_id,
                event_name,
                event_time,
                duration_seconds,
                warning_number

            )

            VALUES (?, ?, ?, ?, ?)

        """, (

            session_id,
            event_name,
            event_time,
            round(duration, 2),
            warning_number

        ))

        connection.execute("""
            UPDATE exam_sessions

            SET total_warnings = (
                SELECT COUNT(*)
                FROM warnings
                WHERE session_id = ?
            )

            WHERE session_id = ?

        """, (session_id, session_id))


def finish_session(
    session_id,
    duration,
    status="Completed"
):

    end_time = datetime.now().isoformat(
        timespec="seconds"
    )

    with get_connection() as connection:

        connection.execute("""
            UPDATE exam_sessions

            SET end_time = ?,
                duration_seconds = ?,
                status = ?

            WHERE session_id = ?

        """, (

            end_time,
            round(duration, 2),
            status,
            session_id

        ))

    print("Exam session completed")


def get_all_sessions():

    with get_connection() as connection:

        records = connection.execute("""
            SELECT *

            FROM exam_sessions

            ORDER BY start_time DESC

        """).fetchall()

        return [dict(row) for row in records]


def get_session_warnings(session_id):

    with get_connection() as connection:

        records = connection.execute("""
            SELECT *

            FROM warnings

            WHERE session_id = ?

            ORDER BY warning_id ASC

        """, (session_id,)).fetchall()

        return [dict(row) for row in records]


def get_warning_summary(session_id):

    with get_connection() as connection:

        records = connection.execute("""
            SELECT

                event_name,
                COUNT(*) AS total

            FROM warnings

            WHERE session_id = ?

            GROUP BY event_name

            ORDER BY total DESC

        """, (session_id,)).fetchall()

        return [dict(row) for row in records]


if __name__ == "__main__":

    initialize_database()

    print("=" * 45)
    print("AI EXAM MONITOR DATABASE")
    print("=" * 45)

    print("Database:", DB_PATH)
    print("Tables created successfully")
    print("1. exam_sessions")
    print("2. warnings")

    sessions = get_all_sessions()

    print("Total exam sessions:", len(sessions))

    print("=" * 45)
