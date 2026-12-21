# Структура проекта «Система заметок»

- `app.py` — точка входа: регистрация модулей, обработчики 404/500, фильтр стикеров, запуск.
- `database.py` — подключение к SQLite, создание таблиц USER, NOTE, TAG, NOTE_TAG, ATTACHMENT, миграция `is_hidden`.
- `routes/auth.py` — регистрация, вход, выход.
- `routes/notes.py` — заметки, теги, поиск, фильтр по датам, скрытие, корзина, вложения, экспорт.
- `templates/` — HTML-шаблоны: `base.html`, `login.html`, `register.html`, `index.html`, `edit.html`, `trash.html`, `error.html`.
- `static/` — `style.css`, `app.js`, `logo.svg`, `cat-sticker.svg` (или `.png`).
- `uploads/` и `notes.db` — создаются при первом запуске, в Git не хранятся.
- `requirements.txt` — зависимости (Flask, gunicorn).
- `README.md`, `CHANGELOG.md`, `TASKS.md`, `PROJECT_STRUCTURE.md` — документация проекта.