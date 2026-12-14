# Scoring evidence

## Live Gemini benchmark

On December 15, 2026, the application's technical rubric scored three fictional answers with `gemini-3.1-flash-lite`. Each answer responded to the same question about processing and verifying a CSV larger than available RAM.

| Answer | Overall / 10 | Technical accuracy | Relevance | Communication | Problem solving | Conceptual understanding | Completeness |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Strong | 8.85 | 9 | 10 | 9 | 8 | 9 | 8 |
| Average | 5.95 | 7 | 8 | 5 | 5 | 6 | 3 |
| Weak | 1.75 | 1 | 4 | 3 | 1 | 1 | 1 |

- **Strong.** Gemini recognized streaming, line numbers for malformed input, verification, and peak memory measurement.
- **Average.** Gemini recognized the generator approach and flagged vague verification and missing malformed-row handling.
- **Weak.** Gemini flagged that loading the entire file into a list defeats the memory constraint and that the answer omitted verification.

The benchmark passed the expected ordering. Gemini also cited tools and parallelization as gaps in the strong answer, even though those details were optional. These three examples check ranking for one question. Scoring accuracy and fairness would require a larger evaluation with human-rated answers.

A separate live Gemini check used a temporary in-memory database and fictional interview data. It verified question planning, behavioral and technical scoring, a follow-up, the transcript, the completed report, and PDF generation.

## Reproduce the checks

From the backend directory, run the existing application scorer with a chosen provider.

~~~powershell
.\.venv\Scripts\python.exe -m checks.scoring_benchmark
.\.venv\Scripts\python.exe -m checks.scoring_benchmark --live --provider gemini
~~~

The first command checks the format with synthetic Demo mode scores. The second uses `GEMINI_API_KEY` from the backend environment or the Git-ignored root `.env`. It prints live criterion scores and feedback. The live check allows up to two requests per answer, an output cap of 1,100 tokens per request, and a conservative 32,000-unit reservation limit. This Gemini run reserved 14,065 units. Reservations measure internal budget rather than provider billing.

Live OpenAI has yet to be verified. To test it, set `OPENAI_API_KEY` and use `--live --provider openai`.
