import sqlite3
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path


class HelpdeskTests(unittest.TestCase):
    def setUp(self):
        temporary_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temporary_dir.cleanup)
        self.database = Path(temporary_dir.name) / "test.db"

    def cli(self, *args, success=True):
        result = subprocess.run(
            [sys.executable, str(Path(__file__).with_name("helpdesk.py")),
             "--db", str(self.database), *args],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0 if success else 1, result.stderr)
        return result

    def test_priority_filter_and_history(self):
        self.cli("add", "Low priority", "--priority", "low")
        self.cli("add", "Customer's login", "--priority", "high")
        listing = self.cli("list").stdout
        self.assertLess(listing.index("#2"), listing.index("#1"))
        self.cli("move", "2", "in-progress")
        self.cli("move", "2", "resolved")
        self.assertNotIn("#2", self.cli("list", "--status", "open").stdout)
        self.assertIn("in-progress -> resolved", self.cli("history", "2").stdout)
        self.cli("move", "2", "open")
        self.assertIn("resolved -> open", self.cli("history", "2").stdout)

    def test_invalid_transition_and_missing_ticket(self):
        self.cli("add", "Example")
        self.assertIn("can only move", self.cli("move", "1", "resolved", success=False).stderr)
        self.assertIn("[open]", self.cli("list").stdout)
        self.assertIn("No status changes", self.cli("history", "1").stdout)
        self.assertIn("does not exist", self.cli("move", "99", "in-progress", success=False).stderr)

    def test_failed_event_write_rolls_back_ticket_update(self):
        self.cli("add", "Example")
        with closing(sqlite3.connect(self.database)) as db:
            db.executescript("""
                CREATE TRIGGER reject_event BEFORE INSERT ON ticket_events
                BEGIN
                    SELECT RAISE(ABORT, 'test event failure');
                END;
            """)
        self.assertIn("test event failure", self.cli("move", "1", "in-progress", success=False).stderr)
        self.assertIn("[open]", self.cli("list").stdout)
        self.assertIn("No status changes", self.cli("history", "1").stdout)

    def test_search_by_title(self):
        self.cli("add", "Customer's login fails")
        self.cli("add", "Update onboarding copy")

        result = self.cli("list", "--search", "CUSTOMER'S LOGIN")

        self.assertIn("Customer's login fails", result.stdout)
        self.assertNotIn("Update onboarding copy", result.stdout)

        
