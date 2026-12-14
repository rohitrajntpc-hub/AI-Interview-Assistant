# Five-minute placement demo

Use the local frontend at [localhost:5173](http://localhost:5173) with the backend running in Demo mode. The [setup guide](../README.md#windows-setup) has the commands. The public route /demo works without a backend and shows a read-only sample generated from three fictional answers.

| Time | Show | Explain |
| --- | --- | --- |
| 0:00–0:40 | Open /demo and expand a question. | The weighted rubric explains individual scores. Confidence is an estimate and the badges identify mock results. |
| 0:40–1:30 | Sign in, choose Python and Maya, and start a session. | A user can tailor difficulty, duration, persona, and resume context. Use a synthetic resume if showing an upload. |
| 1:30–2:40 | Submit two short answers. Reload once to show the saved transcript. | FastAPI saves the interview turn in PostgreSQL. The frontend displays streamed replies and uses the same turn ID if it needs to retry. |
| 2:40–3:40 | End the interview. Open a rubric, then download the PDF. | Feedback is tied to the candidate’s answers and can be revisited in interview history. |
| 3:40–5:00 | Show the code and verification checks. | Discuss the ownership checks, rotating refresh cookies, the provider boundary for Demo mode, Gemini, and OpenAI, and Playwright flows with mocked browser media. |

Sample answer for the technical question: “I use a generator to stream one row at a time and keep peak memory bounded. I’d test empty input and malformed rows before comparing peak memory on a large file.”

If the hosted backend is unavailable, start with the sample report and use the local app for the full workflow.
