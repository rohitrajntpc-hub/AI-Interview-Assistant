# AI Interview Assistant

A role-based interview practice app with private PDF resumes, resumable interviews, and downloadable feedback. Demo mode uses deterministic questions and sample scores. The dashboard, interview screens, report history, and PDFs identify demo evaluations.

## See the project in five minutes

[Watch the 65-second demo (MP4)](docs/media/interviewai-demo.mp4?raw=true) showing an interview answer, its follow-up, a previous-attempt comparison, and PDF download.

- Open [the local sample report](http://localhost:5173/demo) after starting the frontend to explore a completed Python interview. The sample uses fictional answers and is marked **Demo mode**. It works without an account or API connection.
- Run the full flow locally to show role and persona selection, a resumed interview, rubric-based feedback, and PDF export. [Five-minute walkthrough](docs/DEMO.md)
- Review the [verification workflow](.github/workflows/verify.yml) and [recorded test evidence](docs/SELFTEST_REPORT.md).

![Sample Python interview report](docs/images/sample-report.png)

```mermaid
flowchart LR
    Browser["React UI"] --> API["FastAPI"]
    API --> Graph["LangGraph interview flow"]
    Graph --> Provider["Demo, Gemini, or OpenAI"]
    API --> DB[("PostgreSQL")]
    API --> Files["Private resume and report files"]
```

## Live AI scoring

Google Gemini (`gemini-3.1-flash-lite`) scored three fictional answers to the same Python question about processing a CSV larger than RAM. These are weighted scores from the app's live rubric.

| Answer | Score / 10 | Feedback from the run |
| --- | ---: | --- |
| Strong | 8.85 | Recognized streaming, malformed-row handling, and peak memory measurement. |
| Average | 5.95 | Recognized the generator approach and flagged missing error handling and an underspecified correctness check. |
| Weak | 1.75 | Flagged that loading the whole file violates the memory limit and that the answer omitted verification. |

Demo mode uses synthetic scores and is labeled in the app. [Criterion scores, limitations, and benchmark command](docs/SCORING.md)

## Windows setup

Use PowerShell 7. The tested setup uses Node 24, Python 3.11, Git, and PostgreSQL 18. The current frontend toolchain needs Node 22.12+ or a supported newer LTS. All project files, application data, dependencies, logs, and package caches for the Windows setup live on D:.

```powershell
Set-Location D:\AI-Interview-Assistant
$setupStarted = Get-Date
.\scripts\setup-dev.ps1 -InstallBrowsers
```

The script selects `D:\dev-tools\python311\tools\python.exe` when available, creates `backend\.venv`, installs with the venv's pip and frontend npm, generates an ignored `.env` with random development secrets, initializes PostgreSQL on port 55432, and upgrades Alembic. The default PostgreSQL binaries are at `D:\PostgreSQL\18\bin`. Override these choices with `-Python` or `-PostgresBin`. Use `-ExternalPostgres` with a configured `.env` to connect to an existing database. Browser installation is needed for Playwright.

Open separate terminals in the project folder.

```powershell
.\scripts\run-dev.ps1 backend
```

```powershell
.\scripts\run-dev.ps1 frontend
```

The app is at [localhost:5173](http://localhost:5173), the OpenAPI UI is at [localhost:8000/docs](http://localhost:8000/docs), and [localhost:8000/health](http://localhost:8000/health) verifies database connectivity. Register an account to begin.

The Windows setup uses native PostgreSQL. Before using the alternative Compose service, verify Docker Desktop's disk image under **Settings → Resources → Advanced → Disk image location**. Move it to `D:\docker-data` in Docker Desktop if necessary. Compose uses a named volume. Stop the local cluster before starting Compose on the same port, and use a database password that matches `POSTGRES_PASSWORD` in `.env`.

```powershell
& 'D:\PostgreSQL\18\bin\pg_ctl.exe' stop -D 'D:\AI-Interview-Assistant\data\postgres' -m fast -w
```

## Choose an interviewer

On **Start Interview**, choose Maya or Sofia, Alex or Daniel, or **No preference**. The server resolves No preference when creating a session and keeps that interviewer for the whole interview. Preview a selected persona with **Play sample voice**. In **Settings**, set a default interviewer, preferred language and voice, speech speed, pitch, or mute. **Test voice** previews the current settings. Browser and OS voice availability determine which installed voice can play.

New passwords require 12 characters. Existing accounts can continue signing in with their current password. The API limits JSON writes to 128 KiB and keeps the 5 MiB PDF limit. It redacts submitted values from validation errors.

## Configuration

| Variable | Purpose |
| --- | --- |
| `DATABASE_URL` | PostgreSQL connection string. Local setup generates credentials for the development cluster. |
| `JWT_SECRET` | Private random value of at least 32 bytes. Local setup generates it. |
| `APP_ENV`, `CORS_ORIGINS` | Deployment environment and comma-separated allowed browser origins. |
| `COOKIE_SECURE`, `COOKIE_SAMESITE`, `COOKIE_PATH` | Refresh cookie policy. Local defaults are `false`, `lax`, and `/auth`. |
| `AI_MODE` | Use `mock` for Demo mode, or `gemini` or `openai` for live scoring. Restart the backend after changes. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Gemini backend credentials and model in the Git-ignored `.env`. The model defaults to `gemini-3.1-flash-lite`. |
| `OPENAI_API_KEY`, `OPENAI_MODEL` | OpenAI backend credentials and model in the Git-ignored `.env`. |
| `DATA_DIR`, `UPLOAD_DIR`, `REPORT_DIR`, `LOG_DIR` | Local base and overrides for private documents and logs. |
| `MAX_QUESTIONS`, `MAX_AI_TOKENS` | Per-interview limits. Live AI requests reserve input and maximum output budget before each attempt. |
| `POSTGRES_PASSWORD` | Local setup or Compose PostgreSQL initialization. |
| `VITE_API_URL` | Frontend API base URL. Defaults to `http://localhost:8000`; set this in the frontend build environment when deploying. |

## Structure

```text
AI-Interview-Assistant/
  backend/
    alembic/versions/       Database migrations
    app/
      ai/                   LLMProvider, LangGraph, questions, scoring rubric
      api/                  Auth, resumes, interviews, AI, reports
      core/                 Settings and rate limiting
      database/
      models/
      schemas/
      services/
    tests/
    Dockerfile
    requirements.txt
  frontend/
    src/
      components/  context/  hooks/  layouts/  pages/  services/
    e2e/
    vercel.json
  scripts/                  Environment, setup, and launch scripts
  docs/DEPLOYMENT.md
  data/                     Ignored uploads, reports, logs, and local PostgreSQL
  docker-compose.yml
  .env.example
```

The reference image was unavailable, so the interface uses the supplied navy, lavender, and violet design tokens. The AI avatar uses CSS and Framer Motion. The frontend uses React 18, TypeScript, Vite, Tailwind, React Router, TanStack Query, Axios, Recharts, and Lucide.

## Database

| Tables | Relationships |
| --- | --- |
| `users`, `user_profiles`, `auth_refresh_sessions` | An account owns a profile and refresh sessions. Password hashes use bcrypt. |
| `resumes`, `interviews` | Each belongs to a user. A deleted resume clears existing interview resume references. |
| `interview_sessions`, `interview_questions` | Each interview owns one resumable session and an ordered set of questions. |
| `interview_answers`, `evaluations` | A question has at most one candidate answer and an answer has at most one evaluation. |
| `feedback_reports` | One report per completed interview, keyed by the interview ID used in report URLs. |

Database foreign keys cascade user, interview, question, and answer deletion through owned records. User-scoped history, resume, and refresh-session indexes cover user ID and creation time. API queries scope data to the signed-in user. Uploaded PDF files and generated reports are stored outside the served web root.

## API

| Area | Routes |
| --- | --- |
| Health and API reference | `GET /health`, `GET /docs`, `GET /openapi.json` |
| Auth | `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`; `GET/PATCH/DELETE /auth/me` |
| Dashboard | `GET /dashboard` |
| Resume | `POST /resume/upload`; `GET /resume`; `DELETE /resume/{id}` |
| Interviews | `POST /interviews/create`; `GET /interviews` and `/interviews/{id}`; `POST /interviews/{id}/start`, `/answer`, and `/complete` |
| AI | `POST /ai/generate-questions`, `/ai/evaluate-answer`, `/ai/generate-feedback` |
| Reports | `GET /reports`, `/reports/{id}`, `/reports/{id}/pdf` |

The frontend holds 15-minute access JWTs in memory and renews them using a rotating httpOnly refresh cookie. The backend logs request IDs, routes, timings, and statuses.

Completed reports compare scores with the latest earlier scored attempt for the same role, level, difficulty, duration, and evaluation mode. Available comparisons include overall, technical, communication, and problem-solving scores.

The technical and behavioral rubrics and weights are defined in `backend/app/ai/rubric.py`. Overall is the mean of the weighted per-answer scores. Technical averages accuracy and conceptual understanding for technical questions, and the confidence ring is explicitly estimated using completeness, filler rate, and captured pauses for voice answers. Dashboard score aggregates use the current evaluation mode.

## Verification

```powershell
Set-Location D:\AI-Interview-Assistant
. .\scripts\env-dev.ps1
Push-Location backend
.\.venv\Scripts\python.exe -m alembic check
.\.venv\Scripts\python.exe -m pytest -q --cov=app.services --cov-report=term-missing --cov-fail-under=90
Pop-Location
Push-Location frontend
npm.cmd run build
npm.cmd test
npm.cmd run e2e
npm.cmd audit
Pop-Location
```

Playwright uses ports 5180 and 8010. Use a migrated local PostgreSQL test database for Playwright and the HTTP smoke test. When your project .env points to Neon or another hosted database, set a local test DATABASE_URL in the PowerShell process before starting these checks. It creates and removes a test account. PDF export uses ReportLab because the Windows WeasyPrint probe could not load `libgobject-2.0-0`. The automated accessibility checks cover the dashboard, live interview, and report on the browser flow.

### Live conversation

Pick an interviewer in Start Interview or set a default in Settings. Each interviewer introduces themselves as AI and can repeat, clarify, skip, or pause a question. The transcript persists on reload. Scores appear in the completed report.

The live answer endpoint supports Server-Sent Events with the same authenticated POST used for JSON. The browser previews validated reply sentences as they arrive. If the stream is unavailable or drops before confirmation, the same turn ID lets the browser safely retry with JSON. The saved reply supplies the transcript and sentence-by-sentence speech.

In Voice mode, click **Speak** to interrupt playback and arm the microphone. Review the editable transcript before sending. The default end-of-speech pause is 1800 ms. Set the frontend process variable below to any value from 1500 to 2500 ms before starting Vite.

~~~powershell
$env:VITE_SPEECH_END_MS = '2000'
.\scripts\run-dev.ps1 frontend
~~~

Browser speech recognition and synthesis depend on browser and OS support. Voice and language settings apply to browser speech. The camera uses a local video stream. PDF resume extraction requires selectable text, a PDF of 5 MiB or less, and at most 30 pages. OCR and OpenAI speech are outside this release. Live Gemini scoring and the interview workflow were verified with fictional content. OpenAI contracts are covered by simulated responses. Live modes send relevant interview context, including answers and any selected resume details, to the chosen provider. Production in-memory rate limits apply to one API process.

See [deployment instructions](docs/DEPLOYMENT.md) for Vercel with Railway or Render.

The development setup installs Ruff, mypy, and pip-audit in the project venv. Run the full suite from the root:

~~~powershell
.\scripts\check-all.ps1 -Label local
.\scripts\check-all.ps1 -SelfTest -Label round-1
~~~

It runs pytest with service coverage, Ruff, mypy, Alembic drift detection, pip-audit, TypeScript, ESLint, Vitest, the production build, Playwright and axe, and npm audit. PostgreSQL migration tests create and drop a disposable database on the local server using the development database credentials. Use a local role with CREATE DATABASE permission. Logs are under data/logs/audit/local. The -SelfTest switch also runs the HTTP smoke test and C: profile audit, and saves logs and browser captures under data/logs/selftest/round-1. See [SELFTEST_REPORT.md](docs/SELFTEST_REPORT.md) for the latest test evidence.

Registration returns the same HTTP 202 message without a session cookie for new and existing email addresses. Sign in through POST /auth/login to start a session.

The API exposes GET /health/live and GET /health/ready. GET /health still checks readiness for existing clients. POST /interviews/create accepts interviewer_persona_id, and GET/PATCH /auth/me includes default_interviewer_persona, voice_rate, voice_pitch, and voice_muted. The OpenAPI UI lists allowed values. Report responses include the selected interviewer's closing message.

Run the read-only profile audit after setup to check common C: package caches and temp locations. Pass the setup start time to the script.

```powershell
.\scripts\check-c-drive.ps1 -Since $setupStarted
```
