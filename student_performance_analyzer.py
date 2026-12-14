import sqlite3
from contextlib import closing

DATABASE = "student_performance.db"
PASS_MARK = 40

SUBJECTS = [
    "Math",
    "English",
    "Science",
    "History",
    "Geography",
    "Computer",
    "Art",
    "Physical Education"
]


class InputCancelled(Exception):
    pass


def get_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def setup_database(conn):
    with conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT NOT NULL CHECK(source IN ('sample', 'manual')),
                name TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS subjects (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                position INTEGER NOT NULL UNIQUE
            )
        """)

        conn.execute("""
            CREATE TABLE IF NOT EXISTS marks (
                student_id INTEGER NOT NULL,
                subject_id INTEGER NOT NULL,
                mark INTEGER NOT NULL CHECK(mark BETWEEN 0 AND 100),
                PRIMARY KEY (student_id, subject_id),
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
                FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE
            )
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_marks_student
            ON marks(student_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_marks_subject
            ON marks(subject_id)
        """)

        for position, subject_name in enumerate(SUBJECTS, start=1):
            conn.execute(
                """
                INSERT OR IGNORE INTO subjects (name, position)
                VALUES (?, ?)
                """,
                (subject_name, position)
            )


def safe_input(prompt):
    try:
        return input(prompt).strip()
    except (KeyboardInterrupt, EOFError):
        print()
        raise InputCancelled()


def ask_mark(subject):
    while True:
        text = safe_input(f"{subject} mark (0-100): ")

        try:
            mark = int(text)
        except ValueError:
            print("Please enter a whole number, like 75.")
            continue

        if 0 <= mark <= 100:
            return mark

        print("Mark must be between 0 and 100.")


def ask_name():
    while True:
        name = safe_input("Student name: ")

        if name:
            return name

        print("Name cannot be empty.")


def grade_for(average):
    if average >= 90:
        return "A+"
    elif average >= 80:
        return "A"
    elif average >= 70:
        return "B"
    elif average >= 60:
        return "C"
    elif average >= 50:
        return "D"
    elif average >= 40:
        return "P"
    return "F"


def analyze_scores(scores):
    average = sum(scores) / len(scores)
    highest = max(scores)
    lowest = min(scores)
    result = "Pass" if average >= PASS_MARK else "Fail"
    grade = grade_for(average)

    return average, highest, lowest, result, grade


def validate_scores(scores):
    if len(scores) != len(SUBJECTS):
        raise ValueError("Each student must have exactly 8 marks.")

    for mark in scores:
        if type(mark) is not int or not 0 <= mark <= 100:
            raise ValueError("All marks must be whole numbers from 0 to 100.")


def get_subject_ids(conn):
    rows = conn.execute("""
        SELECT id
        FROM subjects
        ORDER BY position ASC
    """).fetchall()

    return [row["id"] for row in rows]


def save_student(conn, name, scores, source):
    validate_scores(scores)

    subject_ids = get_subject_ids(conn)

    if len(subject_ids) != len(scores):
        raise ValueError("Subject setup is incomplete.")

    cursor = conn.execute("""
        INSERT INTO students (source, name)
        VALUES (?, ?)
    """, (source, name))

    student_id = cursor.lastrowid

    mark_rows = []

    for subject_id, mark in zip(subject_ids, scores):
        mark_rows.append((student_id, subject_id, mark))

    conn.executemany("""
        INSERT INTO marks (student_id, subject_id, mark)
        VALUES (?, ?, ?)
    """, mark_rows)


def load_sample_data(conn):
    sample_students = [
        ("Aisha", [92, 88, 95, 80, 84, 90, 78, 86]),
        ("Ben", [70, 65, 72, 68, 60, 75, 58, 66]),
        ("Carla", [45, 50, 55, 40, 42, 48, 38, 44]),
        ("David", [30, 35, 28, 40, 33, 25, 42, 36]),
        ("Elena", [88, 91, 86, 89, 93, 87, 82, 90]),
        ("Frank", [55, 60, 58, 62, 50, 57, 52, 59])
    ]

    with conn:
        conn.execute("""
            DELETE FROM students
            WHERE source = ?
        """, ("sample",))

        for name, scores in sample_students:
            save_student(conn, name, scores, "sample")

    print("Sample students loaded.")


def add_student_by_input(conn):
    try:
        name = ask_name()
        scores = []

        for subject in SUBJECTS:
            mark = ask_mark(subject)
            scores.append(mark)

        with conn:
            save_student(conn, name, scores, "manual")

        print("Student added.")

    except InputCancelled:
        print("Student was not added.")


def short_text(text, width):
    text = str(text)

    if len(text) > width:
        return text[:width - 1] + "."

    return text


def show_analysis(conn):
    rows = conn.execute("""
        SELECT
            st.id,
            st.name,
            SUM(m.mark) AS total,
            AVG(m.mark) AS average,
            MAX(m.mark) AS highest,
            MIN(m.mark) AS lowest,
            SUM(CASE WHEN m.mark >= ? THEN 1 ELSE 0 END) AS passed_subjects,
            SUM(CASE WHEN m.mark < ? THEN 1 ELSE 0 END) AS failed_subjects
        FROM students st
        JOIN marks m ON m.student_id = st.id
        GROUP BY st.id, st.name
        ORDER BY
            average DESC,
            highest DESC,
            lowest DESC,
            st.name COLLATE NOCASE ASC,
            st.id ASC
    """, (PASS_MARK, PASS_MARK)).fetchall()

    if not rows:
        print("No student data yet. Load sample students or add a student first.")
        return

    students = []

    for row in rows:
        student = dict(row)
        student["result"] = "Pass" if student["average"] >= PASS_MARK else "Fail"
        student["grade"] = grade_for(student["average"])
        students.append(student)

    class_average = sum(student["average"] for student in students) / len(students)
    passed_count = sum(1 for student in students if student["result"] == "Pass")
    failed_count = len(students) - passed_count
    top_student = students[0]

    print()
    print("Student Performance Table")
    print("=" * 78)
    print("Overall result is based on average.")
    print("Ranking tie order: average, highest mark, lowest mark, name, id.")
    print("-" * 78)

    print(
        f"{'Rank':<6}"
        f"{'ID':<5}"
        f"{'Name':<18}"
        f"{'Total':<7}"
        f"{'Avg':<8}"
        f"{'High':<6}"
        f"{'Low':<5}"
        f"{'Passed':<7}"
        f"{'Result':<7}"
        f"{'Grade':<6}"
    )

    print("-" * 78)

    for rank, student in enumerate(students, start=1):
        print(
            f"{rank:<6}"
            f"{student['id']:<5}"
            f"{short_text(student['name'], 17):<18}"
            f"{student['total']:<7}"
            f"{student['average']:<8.2f}"
            f"{student['highest']:<6}"
            f"{student['lowest']:<5}"
            f"{student['passed_subjects']:<7}"
            f"{student['result']:<7}"
            f"{student['grade']:<6}"
        )

    print("-" * 78)
    print(f"Total students: {len(students)}")
    print(f"Class average: {class_average:.2f}")
    print(f"Passed: {passed_count}")
    print(f"Failed: {failed_count}")
    print(f"Top student: {top_student['name']} with {top_student['average']:.2f} average")
    print()


def show_subject_analysis(conn):
    rows = conn.execute("""
        SELECT
            sub.name AS subject,
            st.name AS student,
            m.mark
        FROM marks m
        JOIN subjects sub ON sub.id = m.subject_id
        JOIN students st ON st.id = m.student_id
        ORDER BY
            sub.position ASC,
            m.mark DESC,
            st.name COLLATE NOCASE ASC,
            st.id ASC
    """).fetchall()

    if not rows:
        print("No subject data yet. Load sample students or add a student first.")
        return

    subjects = {}

    for row in rows:
        subject = row["subject"]
        student = row["student"]
        mark = row["mark"]

        if subject not in subjects:
            subjects[subject] = []

        subjects[subject].append((student, mark))

    subject_rows = []

    for subject, entries in subjects.items():
        marks = [mark for student, mark in entries]
        highest = max(marks)
        lowest = min(marks)
        average = sum(marks) / len(marks)

        pass_count = sum(1 for mark in marks if mark >= PASS_MARK)
        pass_rate = pass_count * 100 / len(marks)

        top_names = [
            student for student, mark in entries
            if mark == highest
        ]

        subject_rows.append({
            "subject": subject,
            "average": average,
            "highest": highest,
            "lowest": lowest,
            "pass_rate": pass_rate,
            "top_names": top_names
        })

    print()
    print("Per-Subject Analysis")
    print("=" * 90)
    print(f"Pass rate means marks greater than or equal to {PASS_MARK}.")
    print("-" * 90)

    print(
        f"{'Subject':<18}"
        f"{'Avg':<8}"
        f"{'High':<6}"
        f"{'Low':<5}"
        f"{'Pass Rate':<11}"
        f"{'Top Student(s)':<42}"
    )

    print("-" * 90)

    for row in subject_rows:
        top_names = ", ".join(row["top_names"])

        print(
            f"{row['subject']:<18}"
            f"{row['average']:<8.2f}"
            f"{row['highest']:<6}"
            f"{row['lowest']:<5}"
            f"{row['pass_rate']:<11.1f}"
            f"{short_text(top_names, 41):<42}"
        )

    print("-" * 90)

    weakest = sorted(subject_rows, key=lambda row: row["average"])[:3]

    print("Subjects to watch:")

    for row in weakest:
        print(f"- {row['subject']}: {row['average']:.2f} average")

    print()


def main():
    with closing(get_connection()) as conn:
        setup_database(conn)

        while True:
            print()
            print("Student Performance Analyzer")
            print("1. Load sample students")
            print("2. Add student by input")
            print("3. Show overall analysis table")
            print("4. Show subject analysis")
            print("5. Exit")

            try:
                choice = safe_input("Choose 1 to 5: ")
            except InputCancelled:
                print("Goodbye!")
                break

            if choice == "1":
                load_sample_data(conn)

            elif choice == "2":
                add_student_by_input(conn)

            elif choice == "3":
                show_analysis(conn)

            elif choice == "4":
                show_subject_analysis(conn)

            elif choice == "5":
                print("Goodbye!")
                break

            else:
                print("Please choose 1, 2, 3, 4, or 5.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nProgram closed.")
