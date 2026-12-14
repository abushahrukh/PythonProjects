import sqlite3

DATABASE = "student_performance.db"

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

PASS_MARK = 40


def get_connection():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def setup_database(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            name TEXT NOT NULL,
            subject_1 INTEGER NOT NULL,
            subject_2 INTEGER NOT NULL,
            subject_3 INTEGER NOT NULL,
            subject_4 INTEGER NOT NULL,
            subject_5 INTEGER NOT NULL,
            subject_6 INTEGER NOT NULL,
            subject_7 INTEGER NOT NULL,
            subject_8 INTEGER NOT NULL,
            average REAL NOT NULL,
            highest INTEGER NOT NULL,
            lowest INTEGER NOT NULL,
            result TEXT NOT NULL,
            grade TEXT NOT NULL
        )
    """)
    conn.commit()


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


def save_student(conn, name, scores, source):
    average, highest, lowest, result, grade = analyze_scores(scores)

    sql = """
        INSERT INTO students
        (
            source,
            name,
            subject_1,
            subject_2,
            subject_3,
            subject_4,
            subject_5,
            subject_6,
            subject_7,
            subject_8,
            average,
            highest,
            lowest,
            result,
            grade
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    values = (
        source,
        name,
        *scores,
        average,
        highest,
        lowest,
        result,
        grade
    )

    conn.execute(sql, values)
    conn.commit()


def ask_mark(subject):
    while True:
        value = input(f"{subject} mark (0-100): ").strip()

        if value.isdigit():
            mark = int(value)

            if 0 <= mark <= 100:
                return mark

        print("Please enter a whole number from 0 to 100.")


def add_student_by_input(conn):
    name = input("Student name: ").strip()

    if not name:
        print("Name cannot be empty.")
        return

    scores = []

    for subject in SUBJECTS:
        mark = ask_mark(subject)
        scores.append(mark)

    save_student(conn, name, scores, "manual")
    print("Student added.")


def load_sample_data(conn):
    conn.execute("DELETE FROM students WHERE source = 'sample'")
    conn.commit()

    sample_students = [
        ("Aisha", [92, 88, 95, 80, 84, 90, 78, 86]),
        ("Ben", [70, 65, 72, 68, 60, 75, 58, 66]),
        ("Carla", [45, 50, 55, 40, 42, 48, 38, 44]),
        ("David", [30, 35, 28, 40, 33, 25, 42, 36]),
        ("Elena", [88, 91, 86, 89, 93, 87, 82, 90]),
        ("Frank", [55, 60, 58, 62, 50, 57, 52, 59])
    ]

    for name, scores in sample_students:
        save_student(conn, name, scores, "sample")

    print("Sample students loaded.")


def short_text(text, width):
    text = str(text)

    if len(text) > width:
        return text[:width - 1] + "."

    return text


def show_analysis(conn):
    rows = conn.execute("""
        SELECT id, name, average, highest, lowest, result, grade
        FROM students
        ORDER BY average DESC
    """).fetchall()

    if not rows:
        print("No student data yet. Load sample students or add a student first.")
        return

    summary = conn.execute("""
        SELECT COUNT(*) AS total, AVG(average) AS class_average
        FROM students
    """).fetchone()

    print()
    print("Student Performance Table")
    print("=" * 72)

    print(
        f"{'Rank':<6}"
        f"{'ID':<5}"
        f"{'Name':<18}"
        f"{'Average':<10}"
        f"{'High':<7}"
        f"{'Low':<7}"
        f"{'Result':<9}"
        f"{'Grade':<6}"
    )

    print("-" * 72)

    for rank, row in enumerate(rows, start=1):
        name = short_text(row["name"], 17)

        print(
            f"{rank:<6}"
            f"{row['id']:<5}"
            f"{name:<18}"
            f"{row['average']:<10.2f}"
            f"{row['highest']:<7}"
            f"{row['lowest']:<7}"
            f"{row['result']:<9}"
            f"{row['grade']:<6}"
        )

    print("-" * 72)
    print(f"Total students: {summary['total']}")
    print(f"Class average: {summary['class_average']:.2f}")

    top_student = rows[0]
    print(f"Top student: {top_student['name']} with {top_student['average']:.2f} average")
    print()


def main():
    conn = get_connection()
    setup_database(conn)

    while True:
        print("Student Performance Analyzer")
        print("1. Load sample students")
        print("2. Add student by input")
        print("3. Show analysis table")
        print("4. Exit")

        choice = input("Choose 1 to 4: ").strip()

        if choice == "1":
            load_sample_data(conn)

        elif choice == "2":
            add_student_by_input(conn)

        elif choice == "3":
            show_analysis(conn)

        elif choice == "4":
            print("Goodbye!")
            break

        else:
            print("Please choose 1, 2, 3, or 4.")

    conn.close()


if __name__ == "__main__":
    main()
