import tempfile
import unittest
from pathlib import Path

import database
import service


class ServiceTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / 'test.db'
        database.init_db(self.path)
        database.add_user(self.path, 'employee', 'Ветлицкий Артём Олегович', 'test-hash', 'employee')
        database.add_user(self.path, 'employee2', 'Ракитина Алёна Сергеевна', 'test-hash', 'employee')
        database.add_user(self.path, 'it', 'Северин Кирилл Андреевич', 'test-hash', 'it')
        self.employee = database.find_user(self.path, 'employee')
        self.other = database.find_user(self.path, 'employee2')
        self.it = database.find_user(self.path, 'it')
        self.form = dict(room='205', category='Оборудование', description='Не работает принтер', priority='Средний')

    def create(self, **changes):
        return service.create_request(self.path, self.employee, dict(self.form, **changes))

    def change(self, number, user=None, **changes):
        form = dict(status='В работе', assignee='Северин К. А.')
        form.update(changes)
        service.change_request(self.path, user or self.it, number, form)

    def test_delivery(self):
        number = self.create()
        self.assertEqual(database.get_requests(self.path, self.it)[0]['id'], number)

    def test_ownership(self):
        self.create()
        self.assertEqual(len(database.get_requests(self.path, self.employee)), 1)
        self.assertEqual(database.get_requests(self.path, self.other), [])

    def test_employee_cannot_change(self):
        with self.assertRaises(PermissionError):
            self.change(self.create(), self.employee)

    def test_status_roundtrip(self):
        number = self.create()
        self.change(number)
        self.assertEqual(database.get_requests(self.path, self.employee)[0]['status'], 'В работе')
        self.change(number, status='Выполнена')
        self.assertEqual(database.get_requests(self.path, self.employee)[0]['status'], 'Выполнена')

    def test_required_fields(self):
        for field in ('room', 'description'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.create(**{field: ' '})

    def test_length(self):
        with self.assertRaises(ValueError):
            self.create(description='x' * 2001)

    def test_invalid_category(self):
        with self.assertRaises(ValueError):
            self.create(category='x')

    def test_invalid_priority(self):
        with self.assertRaises(ValueError):
            self.create(priority='x')

    def test_invalid_status(self):
        with self.assertRaises(ValueError):
            self.change(self.create(), status='x')

    def test_invalid_assignee(self):
        with self.assertRaises(ValueError):
            self.change(self.create(), assignee='x')

    def test_assignee_required(self):
        with self.assertRaises(ValueError):
            self.change(self.create(), assignee='Не назначен')

    def test_spoof_owner(self):
        self.create(employee='Другой', owner_id='999', status='Выполнена')
        row = database.get_requests(self.path, self.it)[0]
        self.assertEqual(row['employee'], self.employee['name'])
        self.assertEqual(row['status'], 'Новая')

    def test_search_filter_counts(self):
        number = self.create()
        self.create(description='Нет сети', category='Сеть и интернет')
        self.change(number)
        rows, counts = service.journal(self.path, self.it, 'ПРИНТЕР', 'В работе')
        self.assertEqual(len(rows), 1)
        self.assertEqual(counts, {'Новая': 1, 'В работе': 1, 'Выполнена': 0})

    def test_unique_numbers(self):
        self.assertNotEqual(self.create(), self.create())

    def test_persistence(self):
        number = self.create()
        database.init_db(self.path)
        self.assertEqual(database.get_requests(self.path, self.it)[0]['id'], number)

    def test_not_found(self):
        with self.assertRaises(LookupError):
            self.change(999)

    def test_sql_input(self):
        self.create(description="'; DROP TABLE requests; --")
        self.assertEqual(database.get_requests(self.path, self.it)[0]['description'], "'; DROP TABLE requests; --")


if __name__ == '__main__':
    unittest.main()
