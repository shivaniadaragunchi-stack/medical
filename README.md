# Multi-Tenant Intelligent Telemedicine Triage & Secure Diagnostic Management Platform

A free, open-source, multi-tenant telemedicine triage and diagnostic document management web platform built with **React + Vite + TypeScript + Tailwind CSS**, **FastAPI**, and **PostgreSQL + SQLAlchemy 2 + Alembic**.

> **Clinical Decision-Support Boundary:** This platform provides deterministic triage prioritization, vital-sign red-flag alerts, and specialist routing support only. It **does not** generate or perform clinical/medical diagnoses; licensed clinician review is always required.

## Architecture & Capabilities

- **Strict Multi-Tenant Isolation**: Every clinic (`clinics`) operates as an isolated tenant. Every patient record, triage case, diagnostic document, consultation, and message is scoped by `clinic_id` at both the service and repository layers, and JWT tenant claims are verified against optional `X-Clinic-Slug` headers.
- **Role-Based Access Control (RBAC)**:
  - `clinic_admin`: Provisions clinic staff/specialist/patient accounts and manages clinic workflows.
  - `triage_nurse`: Registers patients, runs decision-support triage intake, uploads diagnostic files, and initiates specialist consults.
  - `specialist`: Reviews routed triage cases, downloads diagnostic documents, and responds in asynchronous consultations (including internal clinician notes).
  - `patient`: Views only their own linked record, triage cases, diagnostic documents, and patient-visible consultation replies.
- **Clinical Decision-Support Triage & Specialist Routing**: Scores vitals (`SpO2`, `BP`, `HR`, `Temp`), pain score, and symptom flags to compute `priority_score` (0–100), `acuity_level` (`emergency`, `urgent`, `semi_urgent`, `routine`), red-flag warnings, and specialist queue routing (`Cardiology`, `Pulmonology`, `Neurology`, `Orthopedics`, `Dermatology`, `Emergency Medicine`, `General Practice`).
- **Secure Diagnostic Document Storage**: Tenant-prefixed storage (`tenants/{clinic_id}/patients/{patient_id}/...`) supporting both local filesystem (`STORAGE_BACKEND=local`) and open-source S3-compatible **MinIO** (`STORAGE_BACKEND=minio`), with MIME type checks, size limits, and SHA-256 checksums.
- **Asynchronous Consultations**: Store-and-forward specialist consultation threads with support for clinician-only internal notes (`is_internal_note=true`) hidden from patient portal views.
- **PHI-Safe JSON Logging**: Structured JSON logs (`app/core/logging.py`) redact sensitive keys (`patient_*`, `dob`, `ssn`, `mrn`, `symptoms`, `notes`, `email`, `phone`, `password`, `token`, etc.) and never log request/response payloads.

## Project Structure

```text
.
├── backend/
│   ├── alembic/
│   │   ├── versions/0001_initial_telemed_schema.py
│   │   └── env.py
│   ├── app/
│   │   ├── core/             # config.py, security.py (PBKDF2 + HS256 JWT), logging.py (JSON + PHI redaction)
│   │   ├── db/               # base.py, session.py, seed.py
│   │   ├── models/           # clinic.py, patient.py, triage.py, document.py, consultation.py
│   │   ├── repositories/     # clinic, patient, triage, document, consultation repositories
│   │   ├── routers/          # auth, clinics, patients, triage, documents, consultations, health
│   │   ├── schemas/          # Pydantic v2 schemas
│   │   ├── services/         # auth, patient, triage, document, consultation, storage, health
│   │   ├── deps.py           # JWT + tenant binding + RBAC dependencies
│   │   ├── main.py           # FastAPI application entrypoint
│   │   └── worker.py         # Celery worker for async notifications
│   ├── tests/                # Pytest suite (health, security, logging, tenant isolation, triage workflow)
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── pyproject.toml
│   └── requirements.txt
├── database/
│   └── init.sql              # PostgreSQL initialization script
├── frontend/
│   ├── src/
│   │   ├── components/       # AppLayout + shadcn/ui components
│   │   ├── context/          # AuthContext
│   │   ├── lib/              # Typed API client & Tailwind utils
│   │   ├── pages/            # LoginPage, DashboardPage, TriagePage, PatientsPage, DocumentsPage, ConsultationsPage, ClinicAdminPage
│   │   ├── App.tsx
│   │   └── main.tsx
│   ├── components.json
│   ├── Dockerfile
│   ├── package.json
│   ├── tailwind.config.js
│   └── vite.config.ts
├── .env.example
├── docker-compose.yml
└── README.md
```

## Run Locally with Docker Compose (Recommended)

1. **Create `.env` from template:**

   ```bash
   cp .env.example .env
   ```

   *(Windows PowerShell: `Copy-Item .env.example .env`)*

2. **Start PostgreSQL, Redis, MinIO, Backend, Celery Worker, and Frontend:**

   ```bash
   docker compose up --build
   ```

   The `backend` service runs `alembic upgrade head` automatically and seeds two demo clinics (`northside-clinic` and `metro-heart`) when `SEED_DEMO_DATA=true`.

3. **Open in browser:**

   - **Web App**: http://localhost:5173
   - **Backend API & Swagger Docs**: http://localhost:8000/docs
   - **Health Endpoint**: http://localhost:8000/health
   - **MinIO Console**: http://localhost:9001 (`minioadmin` / `minioadmin`)

## Run Locally Without Docker (Host Dev)

1. **PostgreSQL** (or local SQLite for quick evaluation):
   - With local PostgreSQL running on port `5432`, create DB `telemed_db` and user `telemed_user`, then run:

   ```bash
   cd backend
   pip install -r requirements.txt
   alembic upgrade head
   uvicorn app.main:app --reload --port 8000
   ```

   *(Quick zero-Postgres local test mode: set `DATABASE_URL=sqlite:///./telemed_local.db` and `alembic upgrade head` before `uvicorn app.main:app --reload --port 8000`.)*

2. **Frontend**:

   ```bash
   cd frontend
   npm install
   npm run dev
   ```

## Demo Credentials (When `SEED_DEMO_DATA=true`)

All seeded demo users use password **`DemoPass123!`**:

- **Northside Care Clinic** (`clinic_slug`: `northside-clinic`)
  - Admin: `admin@northside.example.org`
  - Triage Nurse: `nurse@northside.example.org`
  - Cardiology Specialist: `cardio@northside.example.org`
  - Pulmonology Specialist: `pulm@northside.example.org`
  - Patient Portal: `patient@northside.example.org`
- **Metro Heart & Diagnostics** (`clinic_slug`: `metro-heart`)
  - Admin: `admin@metroheart.example.org`
  - Neurology Specialist: `neuro@metroheart.example.org`

## Running Tests & Builds

- **Backend tests (pytest)**:

  ```bash
  cd backend
  python -m pytest -v
  ```

- **Frontend TypeScript check & production build**:

  ```bash
  cd frontend
  npm run build
  ```
