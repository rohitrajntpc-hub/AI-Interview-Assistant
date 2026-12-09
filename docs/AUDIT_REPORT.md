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
