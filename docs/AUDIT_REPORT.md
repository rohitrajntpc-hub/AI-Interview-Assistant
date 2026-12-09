# Interview Assistant audit

## Phase 1 — inventory and baseline

The baseline used the existing WIP frontend restyle on top of commit `6cef59a`. No persona code was present. The original frontend patch was saved under `work/pre-persona-restyle.patch` before edits. The reference image remained unavailable in this checkout.

The inventory covers `backend/app` (AI, endpoints, core, database, ORM models, validation, and services), Alembic migrations, backend tests, `frontend/src` (routes, layout, screens, components, hooks, Axios client, and CSS), frontend Vitest/Playwright tests, and Windows setup, runner, and audit scripts. `git ls-files`, venv package versions, and npm top-level package versions were captured in `data/logs/audit/baseline-{files,python,node}.txt`. Dependency manifests are `backend/requirements.txt`, `backend/requirements-dev.txt`, and `frontend/package*.json`.

| Check | Baseline |
| --- | --- |
| pytest | 12 passed, 94.49% service coverage |
| Ruff | 33 findings |
| mypy | 1 package-discovery error prevented checking |
| Alembic | No schema drift |
| pip-audit | 21 rows, including duplicates, across pip 24.0 and setuptools 65.5.0 |
| TypeScript | Passed, 0 errors |
| ESLint | 1 error, 0 warnings |
| Vitest | 5 passed |
| Vite | Build passed, main JS 455.18 kB, chart JS 411.98 kB |
| Playwright and axe | 1 end-to-end case passed with 9 responsive scans and screenshots |
| npm audit | 0 known vulnerabilities |

Raw logs are in `data/logs/audit/baseline`. Baseline failures are preserved for comparison.

## Findings

| ID | Severity | Baseline location | Root cause | Fix | Verification |
| --- | --- | --- | --- | --- | --- |
| A01 | High | `scripts/setup-dev.ps1:65` | Python 3.11 bootstrap left older pip/setuptools in the venv. | Pending | pip-audit |
| A02 | High | `backend/app/main.py:33` | Framework validation responses could include raw rejected values. | Pending | Redaction regression |
| A03 | High | `backend/app/api/resumes.py:19` | The upload handler's size limit ran after multipart parsing and spooling. | Pending | Upload bounds regression |
| A04 | Medium | `frontend/src/services/api.ts:26` | The response interceptor used an untyped error and allowed session changes to race stale refresh responses. | Pending | Auth client regression |
| A05 | Medium | `frontend/src/App.tsx:16` | Sign-in discarded the requested protected route. | Pending | Protected deep-link check |
| A06 | Medium | `frontend/src/pages/Live.tsx:177` | Interview speech and recording lifecycle were split across controls and did not share an immediate cancellation boundary. | Pending | Speech unit and browser tests |
| A07 | Medium | `frontend/src/pages/Live.tsx:98` | An unsent draft had no navigation protection. | Pending | Draft navigation regression |
| A08 | Medium | `backend/app/ai/workflow.py:78` | Follow-ups were length-driven, with no cross-plan repeat check or score adaptive probe. | Pending | Live workflow regression |
| A09 | Low | `backend/app/services/auth.py:37` | Login errors are generic; direct registration still signals duplicate emails through status. | Pending review | Auth tests |
| A10 | Low | `backend/app/schemas/auth.py:46` and `frontend/src/pages/Live.tsx:192` | Static tooling was absent, and baseline imports, package layout, and an effect dependency failed lint/type checks. | Pending | Ruff, mypy, ESLint |

## Interviewer selection

Four selectable personas and a random option were added. Existing PostgreSQL rows receive Maya, and user profiles default to No preference. The actual persona is resolved once and saved on interview creation. Persona guidance is used in question generation and follow-ups. Assessment uses the shared rubric.

The migration was tested through upgrade, downgrade, legacy-row checks, and full teardown of an isolated PostgreSQL test schema. Both persona E2E cases passed, including persistence after page refresh and account-level mute. The existing frontend restyle was retained where it overlaps the new feature. Reference-image comparison remains outside this audit because the image is unavailable.

## Phase 2 — backend review

- Checked register, login, refresh rotation, logout, cookies, account deletion, role of FastAPI validation, and rate limits. Existing login masking and refresh rotation are preserved. A02 and A03 require regressions before fixes.
- Traced resume upload and deletion, setup, interview reads and writes, report generation/download, and dashboard queries through ownership checks. The existing user-scoped joins and row locks are retained. Resume linking and deleting need a shared owner lock to make the checked ownership invariant hold across concurrent requests.
- Reviewed PDF parse bounds, nullable legacy session state, answer validation, idempotence, interview duration, provider retry and budget behavior, mock source persistence, and exclusion of persona from scoring. Provider prompts treat candidate and resume text as input data. No AI tools are exposed.
- Reviewed session/model constraints, FK delete handling, timezone normalization, migration history, transaction boundaries, and request logs. The existing aggregate queries and feedback joins avoid per-row application queries. An index on the nullable resume FK can reduce database work when deleting resumes.

| ID | Severity | Baseline location | Root cause | Fix | Verification |
| --- | --- | --- | --- | --- | --- |
| A11 | Medium | backend/app/api/interviews.py:40 | Resume ownership was read without serializing against resume deletion. | Pending | Ownership and PostgreSQL migration tests |
| A12 | Medium | backend/app/main.py:59 | Health and readiness shared only a database-dependent endpoint and DB failures were generic 500s. | Pending | Probe regression |

## Phase 3 — frontend review

Reviewed route gates and auth context, Axios error/retry handling, navigation and layout, dashboard and score chart, interview history, setup and resume manager, profile and settings, live interview controls and recognition internals, and report export and detail. TypeScript strict mode was already enabled. Red-state coverage was added for lost deep links, discarding a live draft without confirmation, and late refresh after sign-out. The earlier persona browser tests already exercised both layouts, camera release, mute persistence, and route reload.

| ID | Severity | Baseline location | Root cause | Fix | Verification |
| --- | --- | --- | --- | --- | --- |
| A13 | Low | frontend/src/App.tsx:6 | The route table imported most page code eagerly. | Pending | Production bundle report |
| A14 | Low | frontend/src/pages/History.tsx:17 | Search keystrokes started requests without aborting superseded queries. | Pending | Frontend and browser suite |
