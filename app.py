import os
import sqlite3
from datetime import date
from pathlib import Path

from flask import Flask, current_app, flash, g, redirect, render_template, request, url_for


SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    author TEXT NOT NULL,
    category TEXT NOT NULL,
    isbn TEXT NOT NULL UNIQUE,
    total_copies INTEGER NOT NULL CHECK (total_copies > 0),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS loans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    book_id INTEGER NOT NULL REFERENCES books (id) ON DELETE RESTRICT,
    student_id INTEGER NOT NULL REFERENCES students (id) ON DELETE RESTRICT,
    issued_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    due_date TEXT NOT NULL,
    returned_at TEXT
);
"""


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.environ.get("SECRET_KEY", "local-development-key"),
        DATABASE=os.path.join(app.instance_path, "library.sqlite3"),
    )
    if test_config:
        app.config.update(test_config)

    @app.teardown_appcontext
    def close_db(_error=None):
        database = g.pop("database", None)
        if database is not None:
            database.close()

    os.makedirs(app.instance_path, exist_ok=True)

    with app.app_context():
        init_db()

    @app.route("/")
    def dashboard():
        database = get_db()
        stats = {
            "books": database.execute("SELECT COUNT(*) FROM books").fetchone()[0],
            "students": database.execute("SELECT COUNT(*) FROM students").fetchone()[0],
            "issued": database.execute(
                "SELECT COUNT(*) FROM loans WHERE returned_at IS NULL"
            ).fetchone()[0],
            "available": database.execute(
                """
                SELECT COALESCE(SUM(b.total_copies), 0) -
                       (SELECT COUNT(*) FROM loans WHERE returned_at IS NULL)
                FROM books AS b
                """
            ).fetchone()[0],
        }
        recent_loans = database.execute(
            """
            SELECT loans.id, books.title, students.full_name, loans.issued_at,
                   loans.due_date, loans.returned_at
            FROM loans
            JOIN books ON books.id = loans.book_id
            JOIN students ON students.id = loans.student_id
            ORDER BY loans.id DESC LIMIT 6
            """
        ).fetchall()
        return render_template("dashboard.html", stats=stats, recent_loans=recent_loans)

    @app.route("/books")
    def books():
        search = request.args.get("q", "").strip()
        database = get_db()
        records = database.execute(
            """
            SELECT books.*,
                   books.total_copies - COUNT(
                       CASE WHEN loans.id IS NOT NULL
                                 AND loans.returned_at IS NULL THEN 1 END
                   ) AS available_copies
            FROM books
            LEFT JOIN loans ON loans.book_id = books.id
            WHERE books.title LIKE ? OR books.author LIKE ?
            GROUP BY books.id
            ORDER BY books.title COLLATE NOCASE
            """,
            (f"%{search}%", f"%{search}%"),
        ).fetchall()
        return render_template("books.html", books=records, search=search)

    @app.route("/books/add", methods=("GET", "POST"))
    def add_book():
        if request.method == "POST":
            values, error = validate_book_form(request.form)
            if error:
                flash(error, "error")
            else:
                try:
                    get_db().execute(
                        """
                        INSERT INTO books (title, author, category, isbn, total_copies)
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        values,
                    )
                    get_db().commit()
                    flash("Book added successfully.", "success")
                    return redirect(url_for("books"))
                except sqlite3.IntegrityError:
                    get_db().rollback()
                    flash("That ISBN is already in the catalogue.", "error")
        return render_template("book_form.html", book=None)

    @app.route("/books/<int:book_id>/edit", methods=("GET", "POST"))
    def edit_book(book_id):
        book = get_db().execute(
            "SELECT * FROM books WHERE id = ?", (book_id,)
        ).fetchone()
        if book is None:
            flash("Book not found.", "error")
            return redirect(url_for("books"))

        if request.method == "POST":
            values, error = validate_book_form(request.form)
            if error:
                flash(error, "error")
            else:
                borrowed = get_db().execute(
                    "SELECT COUNT(*) FROM loans WHERE book_id = ? AND returned_at IS NULL",
                    (book_id,),
                ).fetchone()[0]
                if values[4] < borrowed:
                    flash(
                        f"Copies cannot be less than the {borrowed} currently issued.",
                        "error",
                    )
                else:
                    try:
                        get_db().execute(
                            """
                            UPDATE books
                            SET title = ?, author = ?, category = ?, isbn = ?, total_copies = ?
                            WHERE id = ?
                            """,
                            values + (book_id,),
                        )
                        get_db().commit()
                        flash("Book details updated.", "success")
                        return redirect(url_for("books"))
                    except sqlite3.IntegrityError:
                        get_db().rollback()
                        flash("That ISBN is already used by another book.", "error")
        return render_template("book_form.html", book=book)

    @app.route("/books/<int:book_id>/delete", methods=("POST",))
    def delete_book(book_id):
        try:
            cursor = get_db().execute("DELETE FROM books WHERE id = ?", (book_id,))
            get_db().commit()
            flash(
                "Book deleted." if cursor.rowcount else "Book not found.",
                "success" if cursor.rowcount else "error",
            )
        except sqlite3.IntegrityError:
            get_db().rollback()
            flash("This book has loan history and cannot be deleted.", "error")
        return redirect(url_for("books"))

    @app.route("/students")
    def students():
        records = get_db().execute(
            """
            SELECT students.*,
                   COUNT(
                       CASE WHEN loans.id IS NOT NULL
                                 AND loans.returned_at IS NULL THEN 1 END
                   ) AS active_loans
            FROM students
            LEFT JOIN loans ON loans.student_id = students.id
            GROUP BY students.id
            ORDER BY students.full_name COLLATE NOCASE
            """
        ).fetchall()
        return render_template("students.html", students=records)

    @app.route("/students/add", methods=("GET", "POST"))
    def add_student():
        if request.method == "POST":
            values, error = validate_student_form(request.form)
            if error:
                flash(error, "error")
            else:
                try:
                    get_db().execute(
                        "INSERT INTO students (full_name, email, phone) VALUES (?, ?, ?)",
                        values,
                    )
                    get_db().commit()
                    flash("Student registered successfully.", "success")
                    return redirect(url_for("students"))
                except sqlite3.IntegrityError:
                    get_db().rollback()
                    flash("A student with that email is already registered.", "error")
        return render_template("student_form.html", student=None)

    @app.route("/students/<int:student_id>/edit", methods=("GET", "POST"))
    def edit_student(student_id):
        student = get_db().execute(
            "SELECT * FROM students WHERE id = ?", (student_id,)
        ).fetchone()
        if student is None:
            flash("Student not found.", "error")
            return redirect(url_for("students"))

        if request.method == "POST":
            values, error = validate_student_form(request.form)
            if error:
                flash(error, "error")
            else:
                try:
                    get_db().execute(
                        """
                        UPDATE students SET full_name = ?, email = ?, phone = ?
                        WHERE id = ?
                        """,
                        values + (student_id,),
                    )
                    get_db().commit()
                    flash("Student details updated.", "success")
                    return redirect(url_for("students"))
                except sqlite3.IntegrityError:
                    get_db().rollback()
                    flash("A student with that email is already registered.", "error")
        return render_template("student_form.html", student=student)

    @app.route("/students/<int:student_id>/delete", methods=("POST",))
    def delete_student(student_id):
        try:
            cursor = get_db().execute(
                "DELETE FROM students WHERE id = ?", (student_id,)
            )
            get_db().commit()
            flash(
                "Student deleted." if cursor.rowcount else "Student not found.",
                "success" if cursor.rowcount else "error",
            )
        except sqlite3.IntegrityError:
            get_db().rollback()
            flash("This student has loan history and cannot be deleted.", "error")
        return redirect(url_for("students"))

    @app.route("/issue", methods=("GET", "POST"))
    def issue_book():
        database = get_db()
        if request.method == "POST":
            book_id = parse_positive_id(request.form.get("book_id"))
            student_id = parse_positive_id(request.form.get("student_id"))
            due_date = request.form.get("due_date", "").strip()
            if book_id is None or student_id is None or not is_valid_date(due_date):
                flash("Choose a book and student, and enter a valid due date.", "error")
            else:
                book = database.execute(
                    """
                    SELECT books.total_copies - COUNT(
                        CASE WHEN loans.id IS NOT NULL
                                  AND loans.returned_at IS NULL THEN 1 END
                    ) AS available
                    FROM books LEFT JOIN loans ON loans.book_id = books.id
                    WHERE books.id = ? GROUP BY books.id
                    """,
                    (book_id,),
                ).fetchone()
                student = database.execute(
                    "SELECT id FROM students WHERE id = ?", (student_id,)
                ).fetchone()
                if book is None or student is None:
                    flash("The selected book or student no longer exists.", "error")
                elif book["available"] < 1:
                    flash("No copies of this book are currently available.", "error")
                elif due_date < date.today().isoformat():
                    flash("The due date cannot be in the past.", "error")
                else:
                    database.execute(
                        "INSERT INTO loans (book_id, student_id, due_date) VALUES (?, ?, ?)",
                        (book_id, student_id, due_date),
                    )
                    database.commit()
                    flash("Book issued successfully.", "success")
                    return redirect(url_for("history"))

        books_available = database.execute(
            """
            SELECT books.id, books.title, books.author,
                   books.total_copies - COUNT(
                       CASE WHEN loans.id IS NOT NULL
                                 AND loans.returned_at IS NULL THEN 1 END
                   ) AS available_copies
            FROM books LEFT JOIN loans ON loans.book_id = books.id
            GROUP BY books.id HAVING available_copies > 0
            ORDER BY books.title COLLATE NOCASE
            """
        ).fetchall()
        student_records = database.execute(
            "SELECT id, full_name, email FROM students ORDER BY full_name COLLATE NOCASE"
        ).fetchall()
        return render_template(
            "issue_form.html",
            books=books_available,
            students=student_records,
            today=date.today().isoformat(),
        )

    @app.route("/loans")
    def history():
        records = get_db().execute(
            """
            SELECT loans.*, books.title, books.author, students.full_name,
                   students.email
            FROM loans
            JOIN books ON books.id = loans.book_id
            JOIN students ON students.id = loans.student_id
            ORDER BY loans.id DESC
            """
        ).fetchall()
        return render_template("history.html", loans=records)

    @app.route("/loans/<int:loan_id>/return", methods=("POST",))
    def return_book(loan_id):
        database = get_db()
        cursor = database.execute(
            """
            UPDATE loans SET returned_at = CURRENT_TIMESTAMP
            WHERE id = ? AND returned_at IS NULL
            """,
            (loan_id,),
        )
        database.commit()
        if cursor.rowcount:
            flash("Book marked as returned.", "success")
        else:
            flash("Loan not found or the book was already returned.", "error")
        return redirect(url_for("history"))

    return app


def get_db():
    if "database" not in g:
        g.database = sqlite3.connect(current_app.config["DATABASE"])
        g.database.row_factory = sqlite3.Row
        g.database.execute("PRAGMA foreign_keys = ON")
    return g.database


def init_db():
    database = get_db()
    database.executescript(SCHEMA)
    database.commit()


def validate_book_form(form):
    title = form.get("title", "").strip()
    author = form.get("author", "").strip()
    category = form.get("category", "").strip()
    isbn = form.get("isbn", "").strip()
    copies_text = form.get("total_copies", "").strip()
    if not all((title, author, category, isbn, copies_text)):
        return None, "Please complete every book field."
    try:
        copies = int(copies_text)
    except ValueError:
        return None, "Number of copies must be a whole number."
    if copies < 1 or copies > 10000:
        return None, "Number of copies must be between 1 and 10,000."
    return (title, author, category, isbn, copies), None


def validate_student_form(form):
    full_name = form.get("full_name", "").strip()
    email = form.get("email", "").strip()
    phone = form.get("phone", "").strip()
    if not all((full_name, email, phone)):
        return None, "Please complete every student field."
    if len(full_name) > 100 or len(email) > 150 or len(phone) > 30:
        return None, "Please check the length of the name, email, and phone number."
    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        return None, "Enter a valid email address."
    return (full_name, email, phone), None


def parse_positive_id(value):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return parsed if parsed > 0 else None


def is_valid_date(value):
    try:
        date.fromisoformat(value)
    except (TypeError, ValueError):
        return False
    return True


app = create_app()


if __name__ == "__main__":
    app.run(debug=True)
