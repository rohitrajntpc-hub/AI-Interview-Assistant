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

## Phase 4 — fixes and regression results

| ID | Status | Fix | Verification |
| --- | --- | --- | --- |
| A01 | Fixed | Upgrade pip and setuptools inside the D: virtualenv and on new development installs. | Neither package appeared in the rerun; 4 newly published orjson advisories appeared separately. |
| A02 | Fixed | Return allowlisted validation messages and field paths, without raw input or validator context. | test_validation_errors_do_not_echo_rejected_values passed. |
| A03 | Fixed | Enforce declared and streamed request-body bounds before the multipart parser, retaining the actual PDF size limit. | Both transport forms returned 413; encrypted PDF rejection passed. |
| A04 | Fixed | Use typed Axios requests, reject stale generations, and await cookie rotation before revoking the session on logout. | Regression failed before the fix and passed after it. |
| A05 | Fixed | Preserve a same-origin route and query in router state through sign-in. | Sofia signs in from a protected deep link and returns to that URL. |
| A06 | Fixed | Stop speech on mute, mode change, completion, and page exit. Cancel recognition and stop camera tracks on exit or unmount. | Voice preview/cancel Vitest and both browser persona flows. |
| A07 | Fixed | Add a native confirmation dialog for in-app navigation and browser unload protection for unsent answers. | Sofia rejects navigation and retains the draft. |
| A09 | Remaining (low) | Login stays generic, and new registration requires 12 characters. Immediate sign-in still needs a distinct conflict response if an email is already registered. | Existing auth tests and ownership test. |
| A10 | Fixed | Adjust import/package discovery and type annotations, preserve Alembic model registration, and use stable speech effect dependencies. | Ruff, mypy, TypeScript, ESLint, and Alembic checks. |
| A11 | Fixed | Serialize resume association with deletion using the owner lock and index the nullable FK. | Cross-account API regression and isolated PostgreSQL migration round-trip. |
| A12 | Fixed | Add liveness and readiness with structured 503 responses and request IDs. | Readiness outage regression passed. |
| A13 | Fixed | Split protected screens into route chunks and retain the independently lazy-loaded trend chart. | Vite main JS reduced from 455.18 kB to 347.17 kB. |
| A14 | Fixed | Use distinct report/history keys and cancel superseded search HTTP requests. | TypeScript, ESLint and browser navigation. |
| A15 | High, upstream | orjson 3.13.0 is transitive via the LangGraph SDK and LangSmith. The December audit feed added PYSEC-2026-4403 through 4406 with no fixed version. | pip-audit remains nongreen; the feed and PyPI release listing were checked. |

orjson references: [PyPI](https://pypi.org/project/orjson/) · [PYSEC-2026-4403](https://osv.dev/vulnerability/PYSEC-2026-4403) · [PYSEC-2026-4404](https://osv.dev/vulnerability/PYSEC-2026-4404) · [PYSEC-2026-4405](https://osv.dev/vulnerability/PYSEC-2026-4405) · [PYSEC-2026-4406](https://osv.dev/vulnerability/PYSEC-2026-4406).

The backend targeted suite passed 21 tests with 94.75% service coverage. Vitest passed ten tests, and Playwright demonstrated Alex in the two-case run and Sofia in a focused rerun after the sign-in redirect fix. Before-fix logs remain under data/logs/audit.

## Phase 5 — interview quality and reproducible verification

- **A08 fixed.** A follow-up now shifts difficulty by one level on a high or low previous rubric score, targets a missing concept, and yields to the next planned question if it repeats a known prompt. Long demo interviews use distinct primary topics. OpenAI receives distinct-topic instructions and asked/planned prompts; automatic duplicate detection checks normalized wording.
- Generated feedback grounds the first action in a verbatim excerpt of the private answer. Reports include the saved interviewer's closing message. Empty speech has a repeat-or-type prompt.
- The app invokes only the local LangGraph graph and explicitly disables optional LangSmith tracing in the transition scope. The mock API flow succeeded with the optional SDK JSON codec disabled by a regression guard. This reduces exposure in the tested application path while the unpatched transitive orjson package still appears in the dependency audit (A15).
- Added both health probes to the API documentation and documented persona setup, browser voice behavior, request limits, and the D:-based check-all runner.

## Phase 6 — final results

The final rerun corrected the rendered closing message and confirmed that text mode persists when the next question appears. The final browser suite passed using Sofia and Alex. Alex's case sent two concurrent requests for the same question to PostgreSQL and both observed one saved answer. Sofia's case covered the sign-in return path and unsent-draft confirmation.

| Check | Baseline | Final |
| --- | --- | --- |
| pytest / service coverage | 12 passed / 94.49% | 25 passed / 94.88% |
| Ruff | 33 findings | 0 findings |
| mypy | 1 discovery error | 0 issues across 32 source files |
| TypeScript | 0 errors | 0 errors, including browser tests |
| ESLint | 1 error | 0 errors or warnings |
| Vitest | 5 passed | 10 passed |
| Playwright | 1 case | 2 persona cases passed |
| axe and screenshots | 9 responsive views | 18 views, zero axe violations in the tested WCAG A/AA rules |
| Alembic | No schema drift | No schema drift and isolated PostgreSQL upgrade/downgrade passed |
| Main JS / lazy chart | 455.18 kB / 411.98 kB | 347.17 kB / 412.02 kB |
| npm audit | 0 vulnerabilities | 0 vulnerabilities |
| pip-audit | 21 rows including duplicates in two packages | 4 orjson advisories with no fixed release listed |

| Severity | Findings | Fixed | Remaining |
| --- | ---: | ---: | ---: |
| Critical | 0 | 0 | 0 |
| High | 4 | 3 | 1 |
| Medium | 7 | 7 | 0 |
| Low | 4 | 3 | 1 |
| Total | 15 | 13 | 2 |

The two outstanding items are upstream orjson advisories (A15) and the duplicate-registration status signal (A09). The full check command returns a nonzero status for the upstream advisories. The check does not suppress them.

Final command logs and file/dependency inventories are in data/logs/audit/final-verified. Eighteen full-page screenshots, nine per persona, are in work/persona-audit. The screenshots cover dashboard, live interview, and report at 360, 768, and 1280 px. Common C: cache and temp locations had no project writes in the checked window. The C: entries tied to this work were the Codex-provided input attachment, chat transcript, and empty default workspace directories. See the exact paths in data/logs/audit/final-verified/d-drive-audit.txt.

Physical microphone input, audibility and installed voice quality across operating systems, live OpenAI calls, and cloud deployment were outside final verification. The existing completed report remains accessible after older data is migrated. Rate limiting is per process. The application asks OpenAI for semantically distinct topics and rejects normalized text duplicates; perfect semantic deduplication is not established.
