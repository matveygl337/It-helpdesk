import argparse
import getpass
import secrets
import sqlite3
from datetime import timedelta
from pathlib import Path

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
import database
import service

ROOT = Path(__file__).resolve().parent
DEMO_ACCOUNTS = (
    ('employee', 'Ветлицкий Артём Олегович', 'Employee123!', 'employee'),
    ('employee2', 'Ракитина Алёна Сергеевна', 'Employee234!', 'employee'),
    ('it', 'Северин Кирилл Андреевич', 'Support123!', 'it'),
)


def seed_demo(path):
    for login, name, password, role in DEMO_ACCOUNTS:
        if not database.find_user(path, login):
            database.add_user(path, login, name, generate_password_hash(password), role)


def create_app(path, demo=False):
    app = Flask(__name__)
    app.config.update(SECRET_KEY=secrets.token_hex(32), SESSION_COOKIE_HTTPONLY=True,
                      SESSION_COOKIE_SAMESITE='Strict', PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
                      MAX_CONTENT_LENGTH=16000)
    database.init_db(path)
    if demo:
        seed_demo(path)

    def current_user():
        return database.find_user(path, session.get('login', ''))

    def check_form():
        token = session.get('csrf')
        if not token or request.form.get('csrf') != token:
            abort(403)

    def page_data(user):
        query = request.args.get('q', '')
        status = request.args.get('status', 'Все')
        rows, counts = service.journal(path, user, query, status)
        return dict(user=user, rows=rows, counts=counts, query=query, status=status,
                    categories=service.CATEGORIES, priorities=service.PRIORITIES,
                    statuses=service.STATUSES, assignees=service.ASSIGNEES)

    @app.after_request
    def protect(response):
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Content-Security-Policy'] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        return response

    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if request.method == 'POST':
            check_form()
            user = database.find_user(path, request.form.get('login', '').strip())
            password = request.form.get('password', '')
            if user and len(password) <= 256 and check_password_hash(user['password'], password):
                session.clear()
                session['login'] = user['login']
                session['csrf'] = secrets.token_hex(16)
                session.permanent = True
                return redirect(url_for('index'))
            return render_template('login.html', demo=demo, error='Неверный логин или пароль.'), 401
        if 'csrf' not in session:
            session['csrf'] = secrets.token_hex(16)
        return render_template('login.html', demo=demo)

    @app.post('/logout')
    def logout():
        check_form()
        session.clear()
        return redirect(url_for('login'))

    @app.get('/')
    def index():
        user = current_user()
        if not user:
            return redirect(url_for('login'))
        template = 'employee.html'
        if user['role'] == 'it':
            template = 'admin.html'
        return render_template(template, **page_data(user))

    @app.get('/journal')
    def journal():
        user = current_user()
        if not user:
            abort(401)
        return render_template('journal.html', **page_data(user))

    @app.post('/requests')
    def create():
        user = current_user()
        if not user:
            abort(401)
        check_form()
        try:
            number = service.create_request(path, user, request.form)
            flash(f'Заявка №{number} зарегистрирована.')
        except ValueError as error:
            flash(str(error), 'error')
        return redirect(url_for('index'))

    @app.post('/requests/<int:number>/update')
    def update(number):
        user = current_user()
        if not user:
            abort(401)
        check_form()
        try:
            service.change_request(path, user, number, request.form)
            flash('Изменения сохранены.')
        except PermissionError:
            abort(403)
        except LookupError:
            abort(404)
        except ValueError as error:
            flash(str(error), 'error')
        return redirect(url_for('index'))

    @app.errorhandler(sqlite3.Error)
    def db_error(error):
        return 'Не удалось выполнить операцию с базой данных.', 500

    return app


def main():
    parser = argparse.ArgumentParser(description='IT Helpdesk')
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--db', type=Path)
    parser.add_argument('--add-user', nargs=3, metavar=('LOGIN', 'NAME', 'ROLE'))
    args = parser.parse_args()
    if args.demo and (args.host != '127.0.0.1' or args.db):
        parser.error('Демо доступно только на 127.0.0.1 с отдельной базой.')
    path = args.db or ROOT / ('demo.sqlite3' if args.demo else 'helpdesk.sqlite3')
    if args.add_user:
        login, name, role = args.add_user
        password = getpass.getpass('Пароль: ')
        if role not in ('employee', 'it') or not login.strip() or not name.strip() or not 12 <= len(password) <= 256:
            parser.error('Укажите логин, имя, роль employee/it и пароль длиной 12–256 символов.')
        database.init_db(path)
        database.add_user(path, login.strip(), name.strip(), generate_password_hash(password), role)
        print('Пользователь создан.')
        return
    app = create_app(path, args.demo)
    app.run(host=args.host, port=args.port, debug=False)


if __name__ == '__main__':
    main()
