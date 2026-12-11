"""A local help desk with validated ticket transitions and an audit trail."""

import argparse
import sqlite3
import sys
from contextlib import closing

SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    title TEXT NOT NULL,
    priority TEXT NOT NULL CHECK (priority IN ('low', 'normal', 'high')),
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'in-progress', 'resolved'))
);
CREATE TABLE IF NOT EXISTS ticket_events (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    old_status TEXT NOT NULL,
    new_status TEXT NOT NULL,
    changed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""
NEXT_STATUS = {"open": "in-progress", "in-progress": "resolved", "resolved": "open"}


def move_ticket(db, ticket_id, new_status):
    # Acquire the write lock before reading so concurrent moves cannot use stale state.
    db.execute("BEGIN IMMEDIATE")
    row = db.execute("SELECT status FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if row is None:
        raise ValueError(f"Ticket #{ticket_id} does not exist.")
    old_status = row[0]
    if NEXT_STATUS[old_status] != new_status:
        raise ValueError(f"A ticket marked {old_status} can only move to {NEXT_STATUS[old_status]}.")
    db.execute("UPDATE tickets SET status = ? WHERE id = ?", (new_status, ticket_id))
    db.execute(
        "INSERT INTO ticket_events (ticket_id, old_status, new_status) VALUES (?, ?, ?)",
        (ticket_id, old_status, new_status),
    )


def run(db, args):
    if args.command == "add":
        title = args.title.strip()
        if not 1 <= len(title) <= 120 or not all(char.isprintable() for char in title):
            raise ValueError("Enter a single-line title of 1 to 120 printable characters.")
        cursor = db.execute(
            "INSERT INTO tickets (title, priority) VALUES (?, ?)", (title, args.priority)
        )
        return f"Created ticket #{cursor.lastrowid}."
    if args.command == "move":
        move_ticket(db, args.id, args.status)
        return f"Ticket #{args.id} moved to {args.status}."
    if args.command == "history":
        if db.execute("SELECT 1 FROM tickets WHERE id = ?", (args.id,)).fetchone() is None:
            raise ValueError(f"Ticket #{args.id} does not exist.")
        rows = db.execute(
            """SELECT changed_at, old_status, new_status FROM ticket_events
               WHERE ticket_id = ? ORDER BY id""",
            (args.id,),
        )
        return "\n".join(f"{stamp} UTC  {old} -> {new}" for stamp, old, new in rows) or "No status changes."
    rows = db.execute(
        """SELECT id, title, priority, status FROM tickets
           WHERE (? IS NULL OR status = ?)
           AND instr(lower(title), lower(?)) > 0
           ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'normal' THEN 1 ELSE 2 END, id""",
        (args.status, args.status, args.search or ""),
    )
    return "\n".join(f"#{number}  [{priority}] [{status}] {title}" for number, title, priority, status in rows) or "No matching tickets."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="helpdesk.db", help="SQLite database file")
    commands = parser.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="Create a ticket")
    add.add_argument("title")
    add.add_argument("--priority", choices=("low", "normal", "high"), default="normal")

    listing = commands.add_parser("list", help="List tickets by priority")
    listing.add_argument("--status", choices=NEXT_STATUS)
    listing.add_argument("--search", help="Find tickets by title")

    move = commands.add_parser("move", help="Change a ticket's status")
    move.add_argument("id", type=int)
    move.add_argument("status", choices=NEXT_STATUS)

    history = commands.add_parser("history", help="View a ticket's status changes")
    history.add_argument("id", type=int)

    args = parser.parse_args()
    try:
        with closing(sqlite3.connect(args.db)) as db:
            db.execute("PRAGMA foreign_keys = ON")
            db.executescript(SCHEMA)
            with db:
                result = run(db, args)
    except (ValueError, sqlite3.Error) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
