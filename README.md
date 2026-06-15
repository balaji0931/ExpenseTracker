# FairShare — Shared Expenses Tracker

A full-stack web application for flatmates to manage group expenses, import messy CSV data with intelligent anomaly detection, and settle debts fairly.

**Live Demo**: Hosted on [Render](https://expensetracker-xxxxx.onrender.com)

## Features

- **User Authentication** — Register, login, token-based auth
- **Group Management** — Create groups, add/remove members with temporal membership tracking (joined_at/left_at)
- **Expense Tracking** — Add expenses with equal, unequal, percentage, or share-based splits
- **CSV Import** — Upload CSV files with automatic anomaly detection (22+ rule-based checks)
- **Anomaly Review** — Approve or reject flagged anomalies with inline correction (e.g., assign missing payer)
- **Balance Dashboard** — See net balances, itemized breakdowns, and optimized settlement suggestions
- **Multi-currency** — INR and USD support with configurable exchange rates
- **Dark Theme UI** — Modern, responsive React frontend

## Tech Stack

| Layer | Technology |
|-------|------------|
| Backend | Django 5 + Django REST Framework |
| Frontend | React 18 + Vite |
| Database | PostgreSQL (Neon) |
| Auth | Token-based (DRF authtoken) |
| Deployment | Render (with WhiteNoise for static files) |

## Setup Instructions

### Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Create .env file
cp .env.example .env
# Edit .env with your database URL

python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173`, backend on `http://localhost:8000`.

### Environment Variables

Backend `.env`:
```
DATABASE_URL=postgresql://user:pass@host:5432/dbname
SECRET_KEY=your-secret-key
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1
CORS_ALLOWED_ORIGINS=http://localhost:5173
```

Frontend `.env`:
```
VITE_API_URL=http://localhost:8000/api
```

## Project Structure

```
backend/
├── accounts/       # User auth (login, register, token, guest users)
├── groups/         # Groups + temporal membership (joined_at / left_at)
├── expenses/       # Expenses, shares, settlements, balances
├── importer/       # CSV parser, rule-based anomaly detector, import engine
└── config/         # Django settings, URL routing

frontend/
└── src/
    ├── pages/      # Login, Register, Dashboard, GroupDetail, ImportCSV, ImportReport
    ├── components/ # Navbar
    ├── context/    # AuthContext
    └── api.js      # Axios API client
```

## CSV Import Pipeline

Upload `expenses_export.csv` through the Import tab. The pipeline:

1. **Parse** — Normalizes dates (multiple formats), amounts (commas, whitespace, paisa rounding), and names (casing, trimming)
2. **Detect Anomalies** — 22+ rule-based checks: duplicates, missing fields, format issues, settlements disguised as expenses, inactive members, percentage errors, ambiguous dates, and more
3. **Create Records** — Expenses, settlements, and guest users are created with appropriate statuses (`active`, `pending`, `cancelled`, `duplicate`)
4. **Generate Report** — Each anomaly is logged with severity, description, original/corrected values, and required action
5. **User Review** — Flagged items can be approved or rejected with inline corrections (e.g., selecting a payer for missing_payer anomalies)

## Deployment (Render)

The app is deployed as a single Render Web Service:

- **Build command**: `./build.sh` (builds React frontend, installs Python deps, runs migrations, collects static files)
- **Start command**: `gunicorn config.wsgi`
- **Static files**: Served by WhiteNoise middleware
- Django automatically includes `RENDER_EXTERNAL_HOSTNAME` in `ALLOWED_HOSTS`

## Documentation

- [AI_USAGE.md](AI_USAGE.md) — How AI tools were used in development
- [DECISIONS.md](DECISIONS.md) — Decision log with alternatives considered
- [SCOPE.md](SCOPE.md) — Complete anomaly catalog and database schema
