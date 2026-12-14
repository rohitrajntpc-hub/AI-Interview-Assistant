# Scoring evidence

The same Python question is evaluated three times with fictional answers. The task is to process a CSV larger than RAM and verify the result.

| Answer | Evidence the rubric should recognize |
| --- | --- |
| Strong | Streams parsed rows, bounds write batches, handles malformed input, and verifies correctness and peak memory. |
| Average | Identifies streaming and a large-file check. Leaves validation and expected results unspecified. |
| Weak | Loads the whole file, which conflicts with the memory constraint, and supplies no correctness check. |

From the backend directory, run the existing application scorer with a chosen provider.

~~~powershell
.\.venv\Scripts\python.exe -m checks.scoring_benchmark
.\.venv\Scripts\python.exe -m checks.scoring_benchmark --live
~~~

The first command verifies the report format with synthetic Demo mode scores. The second checks that the real provider orders strong above average above weak and prints criterion scores and feedback for review. The live check uses at most two requests per answer, a 1,100-token completion cap per request, and a conservative 32,000-unit reservation limit. Budget units are an internal bound. Provider billing and accuracy require separate evidence.

**Live OpenAI not verified.** The project has no OpenAI key configured. The Demo mode check completed and the live command exited before contacting a provider. These three cases are a ranking sanity check. They do not establish scoring accuracy or fairness.
