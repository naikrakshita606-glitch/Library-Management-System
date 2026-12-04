# Library Management System

A beginner-friendly library dashboard built with **Python, Flask, SQLite, HTML, and CSS**. Use it to manage a small library's books and student readers, record checkouts, and track returns.

## Features

- Admin-style dashboard with counts for titles, students, issued books, and available copies
- Add, edit, search, and delete books; search by title or author
- Register, edit, and delete students
- Issue books to registered students with a due date
- Record returns and view the complete issue/return history
- Automatic SQLite database and table creation
- Form validation, helpful success/error messages, and protection for loan history
- Responsive layout for desktop and mobile

> **Learning project note:** This project is intended to run locally as a BCA learning project. It does not include admin login, CSRF protection, or production deployment hardening. Do not expose it to the public internet or enter sensitive real-world student data without adding those protections.

## Project structure

```text
Library-Management-System/
├── .gitignore                 # Ignores Python environments, caches, and local database
├── .vscode/
│   └── extensions.json        # Suggested Python extensions for VS Code
├── README.md                  # Setup, usage, and file-by-file guide
├── app.py                     # Flask routes, validation, and SQLite operations
├── requirements.txt           # Python package dependencies
├── static/
│   └── css/
│       └── style.css          # Dashboard layout, colors, and responsive styles
├── templates/
│   ├── base.html              # Shared page layout, navigation, and messages
│   ├── book_form.html         # Add/edit book form
│   ├── books.html             # Searchable book catalogue
│   ├── dashboard.html         # Dashboard cards and recent activity
│   ├── history.html           # Loan and return history
│   ├── issue_form.html        # Book checkout form
│   ├── student_form.html      # Register/edit student form
│   └── students.html          # Student directory
└── tests/
    └── test_app.py            # Automated tests for the main workflows
```

### What each part does

1. **`app.py`** creates the Flask app and the SQLite tables the first time it starts. Routes (the URLs in the browser) call small functions to list, add, edit, and remove books and students, issue books, record returns, and show the dashboard/history. SQL queries use placeholders for user-provided values. The `loans` table keeps checkout and return records.
2. **`templates/base.html`** is the shared HTML shell. Other templates extend it so the navigation, page header, and feedback messages stay consistent.
3. **Other files in `templates/`** each render one screen: dashboard, catalogue, student directory, forms, or loan history. Flask/Jinja fills the templates with database records.
4. **`static/css/style.css`** styles the pages and adapts the navigation, cards, and tables to smaller screens.
5. **`requirements.txt`** lists Flask, the only external Python package required. SQLite is included with Python.
6. **`tests/test_app.py`** uses Flask's built-in test client and a temporary SQLite database to check catalogue search, validation, issuing, returning, and history protection.
7. **`.vscode/extensions.json`** recommends the Python and Pylance extensions. It is optional; open the project folder in VS Code and select your Python environment.
8. **`.gitignore`** prevents local Python environments, cache files, and the generated database from being committed.

## Run it in VS Code

You need Python 3.9 or newer and VS Code with the Microsoft Python extension.

1. Open this folder in VS Code (**File → Open Folder**).
2. Open the integrated terminal (**Terminal → New Terminal**).
3. Create and activate a virtual environment:

   **Windows PowerShell**
   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, use Command Prompt instead:
   ```bat
   .venv\Scripts\activate.bat
   ```

   **macOS/Linux**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

4. Install Flask:
   ```bash
   python -m pip install -r requirements.txt
   ```
5. Start the server:
   ```bash
   python app.py
   ```
6. Open **http://127.0.0.1:5000** in your browser. Stop the server with **Ctrl+C** in the terminal.

The SQLite database is automatically created at `instance/library.sqlite3` when the app starts. The `instance/` folder is ignored by Git because it contains local application data.

## How to use

1. Select **Books → Add a book** and enter its title, author, category, ISBN, and total number of copies.
2. Select **Students → Register a student** and enter the student's name, email, and phone number.
3. Select **Issue a book**, choose a book and student, then enter a due date.
4. Open **Loan history** to see all checkouts. Select **Mark returned** when a student brings a book back.
5. The available-copy count updates when a book is issued or returned. Search the catalogue using a title or author name.

Books or students with loan history cannot be deleted. This avoids breaking the checkout history; edit their details instead. A book's total stock also cannot be reduced below its number of active checkouts.

## Run the tests

With the virtual environment activated, run:

```bash
python -m unittest discover -s tests -v
```

The tests use a separate temporary database, so they do not change your library's local records.

## Database overview

- **`books`** stores the title, author, category, ISBN, and total copies.
- **`students`** stores each reader's name, email, and phone number.
- **`loans`** links a book and student, and stores the issue date, due date, and optional return timestamp.

Available copies are calculated as total copies minus copies with an active (not yet returned) loan. Return history stays in the `loans` table rather than being erased.

## GitHub

The included `.gitignore` excludes the generated SQLite database and local Python environment. Commit the source files and README, but keep `instance/library.sqlite3` out of source control.
