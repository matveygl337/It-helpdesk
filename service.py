import database

CATEGORIES = ('Оборудование', 'Сеть и интернет', 'Программное обеспечение', 'Другое')
PRIORITIES = ('Низкий', 'Средний', 'Высокий')
STATUSES = ('Новая', 'В работе', 'Выполнена')
ASSIGNEES = ('Не назначен', 'Северин К. А.', 'Луговцова М. Д.')


def create_request(path, user, form):
    room = form.get('room', '').strip()
    description = form.get('description', '').strip()
    category = form.get('category')
    priority = form.get('priority')
    if not room or not description or len(room) > 30 or len(description) > 2000:
        raise ValueError('Заполните кабинет (до 30 символов) и описание (до 2000).')
    if category not in CATEGORIES or priority not in PRIORITIES:
        raise ValueError('Выберите категорию и приоритет.')
    return database.add_request(path, user, room, category, description, priority)


def change_request(path, user, number, form):
    if user['role'] != 'it':
        raise PermissionError('Действие доступно только IT-специалисту.')
    status = form.get('status')
    assignee = form.get('assignee')
    if status not in STATUSES or assignee not in ASSIGNEES:
        raise ValueError('Некорректный статус или исполнитель.')
    if status != 'Новая' and assignee == 'Не назначен':
        raise ValueError('Сначала назначьте специалиста.')
    database.update_request(path, number, status, assignee)


def journal(path, user, query, status):
    counts = dict.fromkeys(STATUSES, 0)
    result = []
    query = query.strip().casefold()
    for row in database.get_requests(path, user):
        counts[row['status']] += 1
        text = f"{row['id']} {row['employee']} {row['room']} {row['category']} {row['description']} {row['assignee']}"
        if status != 'Все' and row['status'] != status:
            continue
        if query in text.casefold():
            result.append(row)
    return result, counts
