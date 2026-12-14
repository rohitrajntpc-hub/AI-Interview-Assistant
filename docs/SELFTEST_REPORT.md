# Interview conversation self-test

Local Windows checkout on D:. Mock mode used the same PostgreSQL-backed API, UI, and report export as a development interview. The OpenAI contract tests used an HTTP transport double.

## Repository structure

| Directory | Responsibility |
| --- | --- |
| `backend/app/ai` | Interview graph, provider output validation, spoken replies, and evaluation rubric |
| `backend/app/services` | Interview transactions, saved conversation and pause state, authorization, uploads, and report storage |
| `backend/alembic`, `backend/tests`, `backend/checks` | Versioned schema, regression tests, and the standalone HTTP smoke test |
| `frontend/src`, `frontend/e2e` | UI, browser media, unit tests, Chromium flows, accessibility, and responsive captures |
| `scripts`, `docs` | D: setup and verification commands, audit evidence, and deployment notes |
| `data`, `work` | Git-ignored runtime data and local working artifacts |

## Preflight fixes

| Severity | Location | Root cause and fix |
| --- | --- | --- |
| Medium | `backend/app/ai/conversation.py` | Removing only a ratio could leave “Your .” in the spoken reply. The new sanitizer assertion failed first. The filter now removes the score phrase. |
| Medium | `backend/app/ai/conversation.py` | Brief opening small talk could reach the evaluator as an answer. Added classification and scenario checks so a polite greeting brings the candidate back to the opening question. |
| Medium | `frontend/src/services/turnTiming.ts` | ESLint rejected two single-assignment timer variables declared with `let`. Both are constants now. Fake-timer tests verify one-shot hints and a resettable speech-end timer. |
| Medium | `backend/tests/test_migrations.py` | The previous migration check reused the development database with a separate schema. It now creates and drops a disposable PostgreSQL database and exercises existing rows through upgrade, downgrade, and re-upgrade. |

## Verification rounds

| Round | Checks | Findings and fixes | Outcome |
| --- | --- | --- | --- |
| Baseline | Backend and frontend static checks, tests, build, audits, and browser. | Four inherited orjson advisories were present. | 25 pytest at 94.88% service coverage, 10 Vitest, 2 Playwright. |
| 1 | Clean rebuild, static checks and audits, pytest and disposable PostgreSQL migrations, Vite build, live HTTP, Chromium, axe, responsive captures, and C: audit. | The codec test hard-coded orjson, which the rebuilt LangGraph SDK replaced with meteorjson. Ruff flagged the changed import layout. Both were fixed. An additional browser regression then reproduced the loss of an unsent draft after a break. The live form now clears only the submitted draft after success. | 29 pytest passed and 1 failed. Ruff failed. Other checks passed, including 13 Vitest, 4 Playwright, and both dependency audits. |
| 2 | Repeated the clean rebuild and the full suite with the draft, score-prompt, and sidebar regressions in place. | Zero new failures. Both package audits reported zero known vulnerabilities. | 31 pytest, 94.66% service coverage, 13 Vitest, 4 Playwright, 33 screenshots, zero axe violations. |

| Severity | Location | Round 1 root cause and verification |
| --- | --- | --- |
| Medium | backend/app/ai/questions.py | Follow-up generation formerly received a numeric score with the prior answer. A failing provider-payload assertion reproduced the exposure. The provider now receives the adjusted difficulty and allowed answer context. |
| Medium | backend/tests/test_coaching.py:47 | The optional-codec guard imported orjson unconditionally. It now guard-tests the installed implementation and the LangSmith shim. The targeted HTTP-path test passed. |
| Low | backend/tests/test_conversation.py:1 | Ruff required a wrapped import group after the new assertion used side_reply. Ruff formatted the import. |
| Medium | frontend/src/pages/Live.tsx:217 and frontend/e2e/interviewer-voice.spec.ts:93 | New transcript messages remounted the response editor even when the Pause button had submitted no draft. The browser test reproduces the lost draft and verifies the timer stays frozen. The editor now resets only on an accepted form submission or a question change. |

## Browser and accessibility checks

Chromium exercised Sofia and Alex in the full interview flows and Daniel and Sofia with simulated speech. The tests cover camera use and permission denial, microphone interruption and silence, text mode, reload, pause and draft retention, navigation, and report export. They assert zero unexpected browser errors or failed requests. The expected unauthenticated refresh and intentionally canceled browser requests are handled by the test.

All seven requested screens have captures at 360, 768, and 1280 px, plus 12 alternate-persona captures. Axe and overflow checks ran at every captured width. Screenshots and PDF exports are under data/logs/selftest/round-2/browser-artifacts. Vite reported no chunk-size warnings. The largest JavaScript asset was 412.02 kB, or 116.89 kB gzip.

## D: drive audit

Both rounds rebuilt the project-local virtual environment, frontend dependencies, and build output on D:. Playwright browsers and package caches are outside the repo under D:\dev-cache. PostgreSQL, uploads, reports, and runtime and verification logs are under the repo's data directory. The profile scan found no recent project cache, temporary files, or user configuration changes in the checked C: locations. Raw command output is under data/logs/selftest/round-1 and round-2. The supplied brief and Codex chat records are managed separately by Codex on C:.

## Mock transcript samples

These three exchanges came from the real-HTTP smoke test against the local API.

| Candidate | Interviewer |
| --- | --- |
| Are you a real person? | Sofia — I’m Sofia, your AI interviewer. I can still help you practice. |
| I don't know | Alex — That’s okay. Start with one thing you’d try, or say skip. |
| I'm a little nervous | Daniel — It’s okay to feel nervous. Take your time and start with one example. |

## Open items

- The demo authentication API distinguishes an already-registered email at sign-up. The existing immediate sign-in contract relies on that response. The issue is tracked as A09 in [the earlier audit](AUDIT_REPORT.md).
- The clean install currently reports deprecation notices for ESLint 9 and transitive whatwg-encoding. The verification commands still pass with the locked frontend dependencies.

## Scope and limits

- Browser interruption is enabled by pressing Speak to arm the microphone. Voice recognition, speech playback, camera permission, and cancellation were exercised with browser doubles or Chromium's fake camera.
- The interviewer returns an atomic server turn. The browser reads the returned text one sentence at a time. Server-side token streaming is outside this implementation.
- Mock off-script handling covers the tested scripts and variations. Follow-up prompts receive bounded excerpts from earlier answers. Full text remains in the session transcript.
- The provider retries malformed or out-of-range scores and rejects a second invalid response. Stored scores are bounded by the schema.
- Live OpenAI, physical microphone hardware, voice quality on other operating systems, and cloud deployment were outside this run. The current root has no `design/reference.png` to compare against.

## Signup and streaming follow-up

Full verification ran with the SelfTest label signup-streaming. All 12 commands returned zero, including the real HTTP smoke test, schema drift check, build, Ruff, mypy, TypeScript, ESLint and both dependency audits.

| Check | Prior full run | Follow-up |
| --- | ---: | ---: |
| pytest | 31 passed | 33 passed |
| Service coverage | 94.66% | 94.66% |
| Vitest | 13 passed | 15 passed |
| Playwright | 4 passed | 4 passed |
| Dependency audit findings | 0 | 0 |
| Axe violations in captured states | 0 | 0 |

- The signup regression demonstrated the original 201 versus 409 signal. The new contract returns identical 202 responses without issuing a login cookie, including when an existing email is submitted with different capitalization. The regression verifies the existing password and profile remain intact. This equalizes the direct signup response. Account creation followed by an attempted sign-in can still reveal account existence.
- The answer SSE tests cover ownership, sentence order, stream interruption, and recovery through JSON with the same turn ID after a save. The browser verifies one transcript entry after fallback and retains sentence-level speech, mute, barge-in and navigation behavior.
- Newly generated screenshots cover the seven requested screens at 360, 768 and 1280 px. Visual review confirmed the question and response controls moved above the transcript, the tablet stepper stays beside the card, and the completion banner and score rings remain visible. The design/reference.png file was absent, so differences against the reference remain unknown.
- Live OpenAI not verified. The project .env had no API key and there were zero live calls.
- Raw logs, the C: audit and the 33 screenshots are under data/logs/selftest/signup-streaming.

## Placement portfolio verification

The full Windows self-test ran against the local PostgreSQL cluster with Demo mode enabled. The Fly liveness probe timed out separately. The project also has a GitHub Actions workflow that uses a disposable PostgreSQL service. The hosted workflow still needs its first run.

| Round | Result |
| --- | --- |
| placement-portfolio | 4 existing browser flows passed. The new sample-report test detected sub-AA contrast in the brand text. |
| placement-verified | All 12 checks passed. 33 pytest tests at 94.66% service coverage, 15 Vitest tests, 5 Playwright tests, and zero axe violations in the checked states. |

The public sample uses a report generated from fictional answers with the mock provider and an isolated test database. Playwright confirmed that it renders with API calls blocked and checks it at 360, 768 and 1280 px.

## Attempt comparison and Fly readiness

The placement-progress run passed the browser flows and flagged an import layout in Ruff. After formatting the import and adding a deploy-config regression check, placement-progress-verified passed all 12 checks with 35 pytest tests, 94.75% service coverage, 16 Vitest tests, and 5 Playwright tests.

The API test verifies that a report compares against the latest earlier scored attempt with matching settings and source. Unrelated accounts, newer interviews, and unscored attempts are excluded. The comparison panel was also captured with fictional API data at 360, 768, and 1280 px, with zero axe violations and no horizontal overflow. Captures are under data/logs/selftest/placement-progress-verified/comparison-captures.

The deploy check verifies the Docker port, Fly port and readiness endpoint, and Vercel rewrite order. The public Fly liveness endpoint timed out before these config changes were deployed. Live hosting and OpenAI remain unverified in this run.
