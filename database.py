import sqlite3
from contextlib import closing
from datetime import datetime


def connect(path):
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON')
    return conn


def init_db(path):
    with closing(connect(path)) as conn:
        conn.executescript('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY, login TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL, password TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('employee', 'it')));
            CREATE TABLE IF NOT EXISTS requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL REFERENCES users(id),
                employee TEXT NOT NULL, room TEXT NOT NULL,
                category TEXT NOT NULL, description TEXT NOT NULL,
                priority TEXT NOT NULL, assignee TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Новая', created_at TEXT NOT NULL);
        ''')


def find_user(path, login):
    with closing(connect(path)) as conn:
        return conn.execute('SELECT * FROM users WHERE login = ?', (login,)).fetchone()


def add_user(path, login, name, password_hash, role):
    with closing(connect(path)) as conn, conn:
        conn.execute('INSERT INTO users (login, name, password, role) VALUES (?, ?, ?, ?)',
                     (login, name, password_hash, role))


def add_request(path, user, room, category, description, priority):
    date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    with closing(connect(path)) as conn, conn:
        cursor = conn.execute('''INSERT INTO requests
            (owner_id, employee, room, category, description, priority, assignee, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
            (user['id'], user['name'], room, category, description, priority, 'Не назначен', date))
        return cursor.lastrowid


def get_requests(path, user):
    with closing(connect(path)) as conn:
        if user['role'] == 'it':
            return conn.execute('SELECT * FROM requests ORDER BY id DESC').fetchall()
        return conn.execute('SELECT * FROM requests WHERE owner_id = ? ORDER BY id DESC',
                            (user['id'],)).fetchall()


def update_request(path, number, status, assignee):
    with closing(connect(path)) as conn, conn:
        cursor = conn.execute('UPDATE requests SET status = ?, assignee = ? WHERE id = ?',
                              (status, assignee, number))
        if cursor.rowcount == 0:
            raise LookupError('Заявка не найдена.')
