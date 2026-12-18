# Chioma Erica Alamu Birthday Experience

A personalised Flask, SQLAlchemy and MySQL birthday website with private, public, waiting-room and family-memory experiences, plus an administrator dashboard.

## Technologies

- Python and Flask
- Flask-SQLAlchemy and Flask-Migrate
- Flask-Login and Flask-WTF
- MySQL using XAMPP
- Bootstrap, Bootstrap Icons and custom CSS/JavaScript
- Pillow for image thumbnails

## Installation

1. Install XAMPP and start MySQL.
2. Create the database:
   `C:\xampp\mysql\bin\mysql.exe -u root -e "CREATE DATABASE IF NOT EXISTS chioma_birthday CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"`
3. Install dependencies:
   `C:/Users/USER/AppData/Local/Programs/Python/Python314/python.exe -m pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and set unique values for `SECRET_KEY`, `APP_ENCRYPTION_KEY`, `ADMIN_INITIAL_PASSWORD` and `INITIAL_BIRTHDAY_ACCESS_CODE`. Generate a session secret and encryption key with:
   `python -c "import secrets; print(secrets.token_urlsafe(48))"`
   `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
   Keep `APP_ENCRYPTION_KEY` private and backed up. Do not change or lose it after setting an encrypted access code or generating share links; without it those values cannot be displayed or decrypted.
   For an existing database, set `SECRET_KEY` and `APP_ENCRYPTION_KEY`; `ADMIN_INITIAL_PASSWORD` and `INITIAL_BIRTHDAY_ACCESS_CODE` are only needed when seeding an empty database.
5. Apply database migrations and seed a fresh database:
   `flask --app setup db upgrade`
   `flask --app setup seed`
   Existing databases should be backed up before applying migrations. Do not run the seed command against an existing installation unless its initialization is intentional.
6. Run:
   `C:/Users/USER/AppData/Local/Programs/Python/Python314/python.exe setup.py`
7. Open `http://127.0.0.1:5055/chioma`

## Railway deployment

The local `setup.py` launch remains unchanged. Railway's Railpack detects the root `main.py` WSGI entry point and installs Gunicorn on Linux; the Gunicorn requirement is skipped on Windows.

1. Connect the repository to a Railway service and use the Railpack builder. Its Flask start command should resolve to `gunicorn --bind 0.0.0.0:${PORT:-8000} main:app`.
2. Add a Railway PostgreSQL or MySQL database and set `DATABASE_URL` to its connection URL (or provide `MYSQL_URL` / `POSTGRES_URL`). The app normalizes standard `postgres://`, `postgresql://`, and `mysql://` URLs. Existing `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD` and `DB_NAME` settings continue to work when no database URL is set.
3. Configure Railway variables for `SECRET_KEY`, `APP_ENCRYPTION_KEY`, `TRUST_PROXY=true` and `SESSION_COOKIE_SECURE=true`. For a new empty database, also set `ADMIN_INITIAL_PASSWORD` and `INITIAL_BIRTHDAY_ACCESS_CODE`.
4. Attach a persistent Railway volume at `/app/instance` so uploaded photos, music and thumbnails survive redeployments.
5. Set Railway's pre-deploy command to `flask --app pkg db upgrade`, after backing up any existing database. For a fresh database, run `flask --app pkg seed` once before opening public traffic; do not make seeding a recurring deploy command.

The Railway database and upload volume are separate from the local XAMPP database and `instance/uploads`. Moving an existing installation requires migrating the database and copying the uploads; update stored media paths if the deployment paths differ. Never commit `.env` or production secrets.

## Administrator credentials

Fresh database initialization requires `ADMIN_INITIAL_PASSWORD`; the default administrator username is `admin`. There is no built-in default password. Change the initial password after the first login in `/admin/account`.

## MySQL configuration

MySQL connection defaults to:

- Host: `127.0.0.1`
- Port: `3306`
- User: `root`
- Password: empty
- Database: `chioma_birthday`

Override these values in `.env`.

## Media storage

Photographs and audio are stored under `instance/uploads/`. Database records store file paths and metadata, not file contents.

## Birthday unlock

The unlock date defaults to 27 December 2026 at 12:00 a.m. Africa/Lagos. Fresh initialization requires `INITIAL_BIRTHDAY_ACCESS_CODE`, which is stored as a one-way password hash. An administrator may select a replacement code in the dashboard; only the replacement can be shown later, and only while the original `APP_ENCRYPTION_KEY` remains configured. Legacy hashed values cannot be recovered. Changing the code does not erase existing visitor progress.

## Sharing and preview

The administrator can generate and revoke private, waiting-room and family-memory bearer links under `/admin/sharing`. Private links still require the configured birthday unlock and access code. Family links provide a standalone shuffled slideshow of enabled family photos; disabling a link also blocks its photo requests. Admin preview uses session-only flags and does not change birthday settings or visitor progress.

## Database migrations

Use Flask-Migrate:

- `flask --app setup db init`
- `flask --app setup db migrate -m "Initial birthday database"`
- `flask --app setup db upgrade`

The application will not silently switch to SQLite or remove existing records.

## Backup

Back up both the `chioma_birthday` MySQL database and the `instance/uploads` directory. Database backups do not include uploaded files.
