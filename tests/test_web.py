import tempfile
import unittest
from pathlib import Path
from app import create_app


class WebTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.app = create_app(Path(temp.name) / 'test.db', demo=True)
        self.app.testing = True
        self.employee = self.app.test_client()
        self.other = self.app.test_client()
        self.it = self.app.test_client()
        self.login(self.employee, 'employee', 'Employee123!')
        self.login(self.other, 'employee2', 'Employee234!')
        self.login(self.it, 'it', 'Support123!')

    def post(self, client, url, data=None):
        with client.session_transaction() as state:
            token = state['csrf']
        return client.post(url, data=dict(data or {}, csrf=token))

    def login(self, client, name, password):
        client.get('/login')
        return self.post(client, '/login', dict(login=name, password=password))

    def create(self, description='Не работает принтер'):
        return self.post(self.employee, '/requests', dict(room='205', description=description,
                         category='Оборудование', priority='Средний'))

    def test_anonymous(self):
        client = self.app.test_client()
        self.assertEqual(client.get('/').status_code, 302)
        self.assertEqual(client.get('/journal').status_code, 401)

    def test_wrong_password(self):
        self.assertEqual(self.login(self.app.test_client(), 'it', 'wrong').status_code, 401)

    def test_delivery_and_roles(self):
        self.assertEqual(self.create().status_code, 302)
        self.assertIn('Не работает принтер', self.it.get('/journal').get_data(as_text=True))
        self.assertNotIn('Не работает принтер', self.other.get('/journal').get_data(as_text=True))
        self.assertIn('Мои заявки', self.employee.get('/').get_data(as_text=True))
        self.assertIn('Все заявки', self.it.get('/').get_data(as_text=True))

    def test_status(self):
        self.create()
        data = dict(status='В работе', assignee='Северин К. А.')
        self.assertEqual(self.post(self.employee, '/requests/1/update', data).status_code, 403)
        self.assertEqual(self.post(self.it, '/requests/1/update', data).status_code, 302)
        self.assertIn('В работе</span>', self.employee.get('/journal').get_data(as_text=True))

    def test_csrf(self):
        self.assertEqual(self.employee.post('/requests', data={}).status_code, 403)
        self.assertEqual(self.app.test_client().post('/login', data={}).status_code, 403)

    def test_logout(self):
        self.post(self.employee, '/logout')
        self.assertEqual(self.employee.get('/journal').status_code, 401)

    def test_escaping(self):
        self.create('<script>alert(1)</script>')
        text = self.it.get('/journal').get_data(as_text=True)
        self.assertIn('&lt;script&gt;', text)
        self.assertNotIn('<script>alert(1)</script>', text)

    def test_invalid_input(self):
        self.create(' ')
        self.assertNotIn('class="ticket"', self.it.get('/journal').get_data(as_text=True))
        self.assertIn('Заполните кабинет', self.employee.get('/').get_data(as_text=True))

    def test_search(self):
        self.create()
        self.create('Нет сети')
        text = self.it.get('/journal?q=принтер').get_data(as_text=True)
        self.assertIn('Не работает принтер', text)
        self.assertNotIn('Нет сети', text)

    def test_missing(self):
        self.assertEqual(self.post(self.it, '/requests/999/update', dict(status='В работе', assignee='Северин К. А.')).status_code, 404)


if __name__ == '__main__':
    unittest.main()
