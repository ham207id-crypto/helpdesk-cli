# Helpdesk CLI

A Python and SQLite app for tracking software support tickets. Create tickets, sort them by priority, filter by status, and inspect each status change.

## Run locally

Requires Python 3.10 or later. Run these commands from the project folder.

```sh
python helpdesk.py add "Login page loops after reset" --priority high
python helpdesk.py add "Update onboarding copy" --priority low
python helpdesk.py list --status open
python helpdesk.py list --status open --search "login"
python helpdesk.py move 1 in-progress
python helpdesk.py move 1 resolved
python helpdesk.py history 1
```

On a fresh database, the login ticket is #1. A ticket moves from open to in-progress to resolved. Moving a resolved ticket to open reopens it. Use `python helpdesk.py --db demo.db list` to work with a separate database. SQLite files are excluded from Git.

## Run the tests

```sh
python -m unittest -v
```

## Design decisions

- The tickets table stores current status. A separate event table preserves status history.
- A write transaction covers the status check, update, and history insert. If the history insert fails, SQLite rolls back the update.
- SQL parameters keep user input separate from SQL statements.

## Make it your own

Try combining title search with a status filter. The tests include a search with an apostrophe and different capitalization.

In an interview, demo a complete ticket workflow and explain why the status update and history insert belong in the same transaction.
