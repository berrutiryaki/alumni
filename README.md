# Alumni

Alumni Tracking & Networking Platform — universities, graduates, and students in one ecosystem.

[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?style=flat-square&logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://postgresql.org)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)](https://docker.com)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow?style=flat-square)](LICENSE)

---

## Overview

Universities lose contact with graduates the moment they leave campus. Alumni solves this by providing a centralized, API-first platform for managing graduate profiles, career tracking, mentorship, and community engagement — keeping institutions and alumni connected long after graduation.

> **Data Dictionary & Documentation Rule:** For field definitions, form mappings, and CRUD endpoint reference, see [ddd.md](ddd.md). **Rule:** Whenever any data model, field, type, form mapping, or CRUD endpoint is added, modified, or deleted, [ddd.md](ddd.md) **MUST** be updated immediately to maintain documentation integrity.

> **Brand & Design System:** For the color palette, typography (`Playfair Display` & `Plus Jakarta Sans`), and a short summary of UI component styling, see [brand.md](brand.md). For the full style reference (tokens, spacing, component specs, do's and don'ts), see [design.md](design.md). **Rule:** Any UI change must follow these two documents; update them if the design changes.

> **Current Status:** Core API skeleton, database models (SQLAlchemy), migrations (Flask-Migrate), seeders, and full CRUD interfaces are live with Swagger documentation.

---

## Modules & Features

### Currently Live

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/` | `GET` | Root portal & quick navigation |
| `/register` | `GET, POST` | Account registration (hashed password via `werkzeug.security`, auto-login) |
| `/login` | `GET, POST` | Session-based user login |
| `/logout` | `POST` | Clears session and logs out |
| `/settings` | `GET, POST` | Self-service profile, career, email, and password settings (authenticated only) |
| `/settings/delete` | `POST` | Permanently deletes the authenticated user's own account |
| `/admin` | `GET, POST` | Admin Panel — full CRUD & role management (`admin` only) |
| `/users` | `GET, POST` | Users & Alumni web CRUD interface (HTML) |
| `/announcements` | `GET, POST` | Announcements web CRUD interface (HTML) |
| `/job-postings` | `GET, POST` | Job Postings web CRUD interface (HTML) |
| `/applications` | `GET, POST` | Job Applications (Action Table) web CRUD interface (HTML) |
| `/404` | `GET` | Generic 404 Not Found page (invalid web requests redirect here) |
| `/api/users` | `GET, POST, PUT, PATCH, DELETE` | Users REST API + nested `/announcements` & `/applications` |
| `/api/announcements` | `GET, POST, PUT, PATCH, DELETE` | Announcements REST API |
| `/api/job-postings` | `GET, POST, PUT, PATCH, DELETE` | Job Postings REST API + nested `/applications` |
| `/api/applications` | `GET, POST, PUT, PATCH, DELETE` | Applications REST API |
| `/api/health` | `GET` | API health check |
| `/api/swagger` | `GET` | Interactive Swagger / OpenAPI documentation (`admin` only) |

### Roadmap

**Alumni Search & Filtering** — Query the alumni directory by graduation year, department, industry, company, location, or skill. Supports both user-facing discovery and institutional reporting.

**Mentorship Network** — Structured mentor-mentee matching with scheduling, goal tracking, and session logging.

**Event Management** — End-to-end event lifecycle: creation, RSVP, attendance tracking, and post-event analytics.

**JWT / Token API Auth** — Token-based authentication for external API clients alongside the live session-based web RBAC.

---

## Authentication & Authorization

The platform implements session-based authentication and strict Role-Based Access Control (**RBAC**) powered by `app/middleware/auth_middleware.py` and `werkzeug.security`.

### Password & Session Security
- **Password Hashing:** Plain-text passwords are never stored. Registration and password updates hash credentials using `werkzeug.security.generate_password_hash` and verify them via `check_password_hash`.
- **Session Hygiene:** `session.clear()` is executed before setting `session['user_id']` on login and registration, and on logout (`POST /logout`) and account deletion (`POST /settings/delete`).
- **Template Context:** `@app.context_processor` injects `current_user`, `current_role`, and `is_admin` strictly from `session.get('user_id')` (never falling back to a default user).

### Roles & Permissions

Five actors are defined in [ddd.md](ddd.md) (`guest` for unauthenticated visitors, plus four stored `users.role` values):

| Capability | `guest` | `student` | `alumni` | `academician` | `admin` |
|---|:---:|:---:|:---:|:---:|:---:|
| View home, public announcements & job postings | ✅ | ✅ | ✅ | ✅ | ✅ |
| Register / Log in / Manage own `/settings` | ❌ *(Register/Login)* | ✅ | ✅ | ✅ | ✅ |
| View Users directory & Applications | ❌ | ✅ | ✅ | ✅ | ✅ |
| Submit Job Applications (`/applications/new`) | ❌ | ✅ | ✅ | ❌ | ✅ |
| Publish & Manage Job Postings (`/job-postings/new`) | ❌ | ❌ | ✅ | ✅ | ✅ |
| Publish & Manage Announcements (`/announcements/new`) | ❌ | ❌ | ✅ | ✅ | ✅ |
| Access Admin Panel, Swagger UI & Manage User Roles (`/admin`, `/api/swagger`) | ❌ | ❌ | ❌ | ❌ | ✅ |

### Auth Middleware & Route Guards (`app/middleware/auth_middleware.py`)
- **Central `before_request` Gatekeeper:** Loads `g.current_user` once per request and enforces role rules centrally on protected web routes.
  - Unauthenticated (`guest`) requests to protected pages redirect (`302`) to `/login?next=<path>`.
  - Authenticated requests lacking the required role return `403 Forbidden` (or structured JSON `401`/`403` on `/api/*` endpoints).
- **Reusable Decorators:**
  - `@login_required` — Requires an active logged-in session.
  - `@roles_required(*roles)` — Restricts a route to explicitly listed lowercase roles.
  - `@admin_required` — Shorthand for `@roles_required("admin")`.
- **Dynamic Role-Based Navigation:** `app/templates/partials/nav.html` renders navigation items and dropdown actions strictly according to `current_user.role`, displaying the active role badge in the top-right header.
- **Self-Service Account Settings (`/settings`):** Logged-in users can update personal & career fields (`name`, `department`, `graduation_year` for alumni, `company`, `job_title`, `location`, `linkedin_url`), change their email (uniqueness validated) and password (current password verified), or permanently delete their account (`POST /settings/delete`). The user's `role` is strictly read-only on `/settings` and can only be modified by an `admin`.

---

## Technology Stack

| Technology | Reason | Trade-off |
|------------|--------|-----------|
| Python 3.12 + Flask 3.x | Minimal boilerplate, fast iteration, large ecosystem | Slower than compiled languages under high concurrency |
| PostgreSQL 16 | Relational integrity, JSONB, built-in full-text search | Higher operational overhead than SQLite; requires proper database administration in production |
| Docker & Docker Compose | Reproducible environment, single-command setup | Requires Docker Desktop; adds a layer between developer and underlying services |
| Antigravity | Integrated agentic AI assistant, free in development | AI output requires human review; suggestions may need iteration |

---

## Getting Started

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/)
- [Git](https://git-scm.com/)

No local Python or PostgreSQL installation is required.

### Run

```bash
git clone https://github.com/berrutiryaki/alumni.git
cd alumni
docker compose up
```

This starts the Flask API and PostgreSQL database together. The API is available at `http://localhost:5000`.

### Verify

```bash
curl http://localhost:5000/
curl http://localhost:5000/alumni
```

### Stop

```bash
# Stop containers, preserve data
docker compose down

# Stop and wipe all data
docker compose down -v
```

### Detached mode

```bash
docker compose up -d
docker compose logs -f
```

---

## Architecture

The project follows a layered **MVC (Model-View-Controller)** architecture extended with dedicated **Middleware**, **Routing**, **Service**, and **Data Generation** layers, serving both server-rendered HTML views and a JSON REST API from a single Flask codebase.

### Request Flow

```text
Client (Browser / API)
  └─► Middleware Layer   (app/middleware/)   — Request logging, Auth & RBAC gatekeeper, 404/5xx guardians
        └─► Route Layer  (app/routes/)       — Flask Blueprints & route-level guards
              └─► Controller Layer (app/controllers/) — Validation, business rules & privacy filtering
                    ├─► Service Layer  (app/services/)  ─► Provider Layer (app/providers/) — Mailtrap API
                    └─► Model Layer    (app/models/)    — SQLAlchemy ORM, relationships & DB persistence
                          └─► View Layer (app/templates/ & JSON) — Jinja2 HTML templates or JSON responses
```

### Application Layers

| Layer | Location | Pattern / Role | Responsibility |
|-------|----------|----------------|----------------|
| **Middleware** | `app/middleware/` | Cross-cutting | Request/response logging (`logger.py`), session & RBAC authorization (`auth_middleware.py`), `401`/`403`/`404`/`5xx` error guardians, and rotating error logs (`error_log.py`). |
| **Routes (Blueprints)** | `app/routes/` | Entry / HTTP mapping | Maps HTTP endpoints to handlers for both HTML pages (`/users`, `/job-postings`, `/applications`, `/announcements`, `/settings`, `/admin`, `/login`, `/register`) and REST API (`/api/*`). |
| **Controllers** | `app/controllers/` | **C** in MVC | Executes business rules, input validation, duplicate prevention (`409 Conflict`), role-based privacy filtering, and delegates persistence to models (`*_controller.py` for HTML, `api_*_controller.py` for JSON). |
| **Services** | `app/services/` | Domain / Orchestration | High-level services: `mail_service.py` (branded transactional emails), `password_reset_service.py` (signed single-use reset tokens), and `oauth_service.py` (GitHub & Google OAuth via Authlib). |
| **Providers** | `app/providers/` | Adapter / Outbound | Abstract provider contracts (`mail_provider.py`) and concrete third-party adapters (`mailtrap_provider.py`) communicating with external APIs. |
| **Models & Database** | `app/models/`, `app/database.py`, `migrations/` | **M** in MVC | SQLAlchemy ORM tables (`User`, `Announcement`, `JobPosting`, `Application`), foreign-key relationships, `to_dict()` serialization, and Flask-Migrate / Alembic schema migrations. |
| **Views & Static Assets** | `app/templates/`, `static/` | **V** in MVC | Dual output: Jinja2 HTML templates styled with `static/css/theme.css` for web users, and JSON payloads (`jsonify`) for REST API consumers. |
| **Factories & Seeders** | `app/factories/`, `app/seeds/` | Dev / Test Data | Factory-pattern generators and seeders for populating realistic users, announcements, job postings, and applications. |

### External Services

| Service | Provider | Purpose | Status |
|---------|----------|---------|--------|
| **Mail** | **Mailtrap** (`app/providers/mailtrap_provider.py` + `app/services/mail_service.py`) | Outbound transactional email delivery via [Mailtrap API](https://docs.mailtrap.io/api-docs) (`sandbox` and `live` modes) for registration welcomes, password resets, job application receipts, status updates, and security alerts. | Live |
| **OAuth 2.0** | **GitHub & Google** (`app/services/oauth_service.py` via `Authlib`) | Social sign-in and auto-registration (`admin` if email is in `ADMIN_EMAILS`, else `alumni`) via `/auth/github/callback` and `/auth/google/callback`. | Live |
| **Media Storage** | **Cloudinary** (`app/services/cloudinary_service.py`) | PDF CV uploads (`alumni/resumes`, max 5 MB) on `/applications/new` and face-cropped `400x400` profile avatar uploads (`alumni/avatars`, max 5 MB) on `/settings`. | Live |
| **Company Logos** | **Logo.dev CDN** (`app/services/logo_service.py`) | Automatic company logo URLs (`company_logo_url`) on job postings, homepage cards, and user profiles via `LOGO_DEV_PUBLISHABLE_KEY` with monogram fallback. | Live |

**OAuth & Admin Whitelist Setup (`.env`):**
```env
ADMIN_EMAILS=admin@example.com
GITHUB_CLIENT_ID=your_github_client_id
GITHUB_CLIENT_SECRET=your_github_client_secret
GOOGLE_CLIENT_ID=your_google_client_id
GOOGLE_CLIENT_SECRET=your_google_client_secret
```
- GitHub Callback URL: `http://127.0.0.1:5000/auth/github/callback`
- Google Callback URL: `http://127.0.0.1:5000/auth/google/callback`

**Mailtrap Setup (`.env`):**
```env
MAIL_PROVIDER=mailtrap
MAILTRAP_MODE=sandbox          # 'sandbox' (Email Testing) or 'live' (Email Sending)
MAILTRAP_API_TOKEN=your_token
MAILTRAP_INBOX_ID=your_inbox_id # required when MAILTRAP_MODE=sandbox
MAIL_FROM_EMAIL=hello@demomailtrap.co
MAIL_FROM_NAME=Alumni Platform
```
```bash
# Verify Mailtrap delivery from CLI
python -m flask --app run test-mail
```

### Directory Structure

```
alumni/
│
├── app/                          # Application package
│   ├── database.py               # SQLAlchemy and Migrate instances
│   │
│   ├── middleware/               # Auth RBAC, request logging & error guardian middlewares
│   │   ├── __init__.py
│   │   ├── auth_middleware.py    # Session loader, central RBAC gatekeeper & role decorators
│   │   ├── logger.py             # Terminal request logger (time, method, route, status, duration)
│   │   ├── not_found_guardian.py # 404 Guardian (JSON reason for API, redirect to /404 for web)
│   │   ├── server_error_guardian.py # 5xx Guardian (catches 5xx & unhandled exceptions with reason)
│   │   └── error_log.py          # File logger appending 404 & 5xx errors to logs/error.logs
│   │
│   ├── models/                   # MODEL layer (SQLAlchemy db.Model)
│   │   ├── __init__.py
│   │   ├── user.py               # User model & table
│   │   ├── announcement.py       # Announcement model & table (FK -> users)
│   │   ├── job_posting.py        # JobPosting model & table (independent)
│   │   └── application.py        # Application Action Table (FK -> users, job_postings)
│   │
│   ├── controllers/              # Controller layer (HTML & JSON API)
│   │   ├── user_controller.py
│   │   ├── api_user_controller.py
│   │   ├── announcement_controller.py
│   │   ├── api_announcement_controller.py
│   │   ├── job_posting_controller.py
│   │   ├── api_job_posting_controller.py
│   │   ├── application_controller.py
│   │   └── api_application_controller.py
│   │
│   ├── services/                 # Application Service layer
│   │   ├── __init__.py
│   │   └── mail_service.py       # Transactional email workflows (welcome, applications, security)
│   │
│   ├── providers/                # External Service Providers (swappable adapters)
│   │   ├── __init__.py
│   │   ├── mail_provider.py      # Abstract MailProvider contract, MailMessage & MailResult
│   │   └── mailtrap_provider.py  # Mailtrap REST API adapter (sandbox & live endpoints)
│   │
│   ├── routes/                   # Route Blueprints
│   │   ├── auth.py               # Auth routes (/register, /login, /logout)
│   │   ├── settings.py           # Self-service account settings (/settings, /settings/delete)
│   │   ├── admin.py              # Admin panel & full data/role management (/admin)
│   │   ├── users.py              # HTML routes (/users)
│   │   ├── api_users.py          # REST API routes (/api/users + nested routes)
│   │   ├── announcements.py      # HTML routes (/announcements)
│   │   ├── api_announcements.py  # REST API routes (/api/announcements)
│   │   ├── job_postings.py       # HTML routes (/job-postings)
│   │   ├── api_job_postings.py   # REST API routes (/api/job-postings + nested routes)
│   │   ├── applications.py       # HTML routes (/applications)
│   │   └── api_applications.py   # REST API routes (/api/applications)
│   │
│   ├── templates/                # Jinja2 HTML views
│   │   ├── base.html             # Shared layout template
│   │   ├── index.html            # Homepage (live stats, latest jobs & announcements)
│   │   ├── login.html            # User login page
│   │   ├── register.html         # User registration page
│   │   ├── settings.html         # Account settings & Danger Zone page
│   │   ├── 404.html              # Generic 404 Not Found page
│   │   ├── admin/                # Admin Panel views
│   │   ├── partials/             # Shared head, role-based nav & footer
│   │   ├── user/
│   │   ├── announcement/
│   │   ├── job_posting/
│   │   └── application/
│   │
│   ├── factories/                # Factory pattern data generators
│   │   ├── user_factory.py       # UserFactory (build, create, create_batch)
│   │   ├── announcement_factory.py # AnnouncementFactory
│   │   ├── job_posting_factory.py # JobPostingFactory
│   │   └── application_factory.py # ApplicationFactory
│   │
│   └── seeds/                    # Database Seeders
│       ├── database_seeder.py    # Main seeder orchestrator
│       ├── user_seeder.py        # Seeds student & alumni records
│       ├── announcement_seeder.py # Seeds announcement records
│       ├── job_posting_seeder.py # Seeds job posting records
│       └── application_seeder.py # Seeds multi-user job applications
│
├── logs/                         # Error log directory (error.logs)
├── migrations/                   # Alembic database migration versions
├── run.py                        # Entry point — app config, middlewares & server startup
├── seed.py                       # CLI script to seed the database
├── ddd.md                        # Data Dictionary & Relationship Matrix
├── brand.md                      # Brand summary: palette, typography, component style
├── design.md                     # Full style reference: tokens, components, do's and don'ts
├── requirements.txt              # Python dependencies
├── Dockerfile                    # Container image definition
├── docker-compose.yml            # Multi-container orchestration (Web + PostgreSQL 16)
├── example.env                   # Example environment variable template
└── README.md
```

### Middleware & Error Handling

1. **Terminal Request Logger (`app/middleware/logger.py`)**
   Logs every incoming HTTP request to the terminal in a tabular format:
   ```text
   time        method   route                           status  duration
   10:20:30    POST     /api/users                      201     18ms
   ```
2. **404 Guardian & Generic `/404` Redirect (`app/middleware/not_found_guardian.py`)**
   - Catches all `404 Not Found` errors and records them in `logs/error.logs`.
   - For `/api/*` routes: returns a structured `404` JSON payload containing `reason`, `path`, and close-match `suggestions`.
   - For web routes: redirects (`302`) invalid URLs or non-existent resource requests to the generic `/404` page (`app/templates/404.html`), displaying the reason and route suggestions.
3. **5xx Guardian (`app/middleware/server_error_guardian.py`)**
   - Catches `500–504` HTTP errors and any unhandled runtime exceptions.
   - Returns structured JSON (for `/api/*`) or an HTML error card (for web routes) with `reason` and `error_type`, while printing the full traceback to the terminal and appending it to `logs/error.logs`.
4. **Error File Logger (`app/middleware/error_log.py`)**
   - Persists all `404` and `5xx` errors to `logs/error.logs` with automatic log rotation (`RotatingFileHandler`).

### Database Migrations & Seeding

**Running Migrations:**
```bash
# Generate a new migration after model changes
python -m flask --app run db migrate -m "Description of changes"

# Apply pending migrations to the database
python -m flask --app run db upgrade
```

**Seeding the Database with Mock Data:**
```bash
# Populate database using factories (Users, Announcements, Job Postings, Applications)
python seed.py

# Or clear existing data first, then seed fresh records:
python seed.py --clean

# Alternatively via Flask CLI:
python -m flask --app run seed
```

**Using Factories Programmatically:**
```python
from app.factories import (
    UserFactory,
    AnnouncementFactory,
    JobPostingFactory,
    ApplicationFactory,
)

# Create single records
student = UserFactory.create_student()
alumni = UserFactory.create_alumni(graduation_year=2020)

# Create batch
users = UserFactory.create_batch(10)
announcements = AnnouncementFactory.create_batch(5)
jobs = JobPostingFactory.create_batch(5)
applications = ApplicationFactory.create_batch(8)
```

---

## Contributing

1. Fork the repository
2. Create a branch: `git checkout -b feature/your-feature`
3. Update documentation: **`ddd.md` must be kept up-to-date with any changes to models, fields, or endpoints.**
4. Commit using [Conventional Commits](https://www.conventionalcommits.org/): `git commit -m 'feat: add mentorship endpoint'`
5. Open a Pull Request

---

## License

[MIT](LICENSE)