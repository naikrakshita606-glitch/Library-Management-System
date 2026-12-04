import os
import tempfile
import unittest
from datetime import date, timedelta

from app import create_app


class LibraryAppTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database_path = os.path.join(self.temp_dir.name, "test.sqlite3")
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-key",
                "DATABASE": self.database_path,
            }
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def add_book(self, title="Python Basics", isbn="ISBN-001", copies="1"):
        return self.client.post(
            "/books/add",
            data={
                "title": title,
                "author": "A. Writer",
                "category": "Technology",
                "isbn": isbn,
                "total_copies": copies,
            },
            follow_redirects=True,
        )

    def add_student(self, email="reader@example.com"):
        return self.client.post(
            "/students/add",
            data={
                "full_name": "A Reader",
                "email": email,
                "phone": "555-0101",
            },
            follow_redirects=True,
        )

    def issue(self, due_date=None):
        return self.client.post(
            "/issue",
            data={
                "book_id": "1",
                "student_id": "1",
                "due_date": due_date or (date.today() + timedelta(days=14)).isoformat(),
            },
            follow_redirects=True,
        )

    def test_dashboard_and_catalogue_search(self):
        self.add_book()
        response = self.client.get("/books?q=python")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Python Basics", response.data)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertIn(b"Available copies", self.client.get("/").data)
        self.assertNotIn(b"Python Basics", self.client.get("/books?q=missing").data)

    def test_duplicate_isbn_and_invalid_book_stock_are_rejected(self):
        self.add_book()
        duplicate = self.add_book(title="Another title")
        self.assertIn(b"ISBN is already", duplicate.data)
        invalid = self.client.post(
            "/books/add",
            data={
                "title": "Bad stock",
                "author": "Writer",
                "category": "Other",
                "isbn": "ISBN-002",
                "total_copies": "0",
            },
            follow_redirects=True,
        )
        self.assertIn(b"between 1 and 10,000", invalid.data)

    def test_issue_decreases_availability_and_return_restores_it(self):
        self.add_book(copies="1")
        self.add_student()
        response = self.issue()
        self.assertIn(b"Book issued successfully", response.data)
        books_page = self.client.get("/books")
        self.assertIn(b"0 available", books_page.data)
        blocked_issue = self.issue()
        self.assertIn(b"No copies", blocked_issue.data)

        with self.app.app_context():
            import sqlite3

            connection = sqlite3.connect(self.database_path)
            loan_id = connection.execute("SELECT id FROM loans").fetchone()[0]
            connection.close()

        returned = self.client.post(
            f"/loans/{loan_id}/return", follow_redirects=True
        )
        self.assertIn(b"Book marked as returned", returned.data)
        self.assertIn(b"1 available", self.client.get("/books").data)
        self.assertIn(b"Returned", self.client.get("/loans").data)

    def test_student_validation_and_history_protect_deletion(self):
        self.add_book()
        self.add_student()
        invalid = self.client.post(
            "/students/add",
            data={"full_name": "Wrong", "email": "not-an-email", "phone": "123"},
            follow_redirects=True,
        )
        self.assertIn(b"valid email", invalid.data)
        self.issue()

        deleted = self.client.post(
            "/books/1/delete", follow_redirects=True
        )
        self.assertIn(b"loan history and cannot be deleted", deleted.data)
        student_deleted = self.client.post(
            "/students/1/delete", follow_redirects=True
        )
        self.assertIn(b"loan history and cannot be deleted", student_deleted.data)


if __name__ == "__main__":
    unittest.main()
