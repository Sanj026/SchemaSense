# When does a valid query give the wrong answer?

Run `python -m app.benchmark` at commit 0a51194 with the development dependencies. The experiment uses hand-authored SQL with known labels. No model is sampled.

## Aggregate consistency

Four questions request the average, maximum, minimum or sum of track duration. Crossing four SQL functions with duration and price creates eight candidates per question. All 32 execute successfully.

| Rule | Correct accepted | Incorrect accepted | Incorrect rejected |
| --- | ---: | ---: | ---: |
| Successful execution | 4 | 28 | 0 |
| Requested aggregate present | 4 | 4 | 24 |

All four remaining errors use the right function on price instead of duration. For example, AVG(unit_price) answers a different question even though the database returns a number. This diagnostic deliberately targets one rule. The 32 cases share one schema and four templates. They cannot estimate performance on unseen user questions. A subsequent evaluation should split by schema and measure column selection, joins, filters and abstentions separately.

## In-process load check

On macOS arm64 with Python 3.14, eight threads completed 200 generation and execution pairs with the expected answer. Median pair latency was 18.59 ms and p95 was 25.85 ms in one run. FastAPI TestClient exercised the offline template and pooled SQLite demo. These timings exclude network transport, remote databases and model inference.

## Application evidence

A defensible project description is “Built a reproducible text-to-SQL diagnostic that exposed 28 executable semantic errors and demonstrated where aggregate checks still fail.” The remaining errors motivate a study of schema grounding. No claim of calibrated uncertainty, model accuracy, cost reduction or energy savings follows from this experiment.

## Local integration verification

Streamlit AppTest drove the offline demo through FastAPI TestClient, including generation and execution. PostgreSQL 16 reported a read-only transaction and MySQL 8.4 refused an insert in a disposable test table with the application parser disabled. These checks cover the execution helper. The UI test uses an in-process transport.

## Live model pilot

For a local run, start Ollama and pull two models such as `qwen2.5-coder:0.5b`
and `qwen2.5-coder:1.5b`. Then run
`python -m app.model_study --local --models qwen2.5-coder:0.5b qwen2.5-coder:1.5b`.
This path requires no account or API key. It uses local CPU and disk resources.

With a free OpenRouter key, run `python -m app.model_study --models MODEL_A:free MODEL_B:free`. This sends 16 synthetic requests with no retries. Only model IDs ending in `:free` are accepted, so the runner rejects paid models before making a request. It emits one JSON report per model. Missing usage or cost stays null. Run only in an isolated environment for model-generated SQL.

Four development cases estimate correctness by aggregate-check outcome using Laplace smoothing. Four separate test questions score those estimates with mean squared probability error (Brier score). Each candidate must match the scalar reference on three data variants. The split shares one synthetic schema. It is too small for reliable calibration or claims about unseen databases.

## Local model results

Two Ollama models ran in a local Docker container on Apple Silicon. The corrected
pilot used eight prompts per model, with four development questions and four test
questions. Each SQL answer was checked on three synthetic databases that varied
amounts, customers and payment flags. One run produced:

| Model | Test correct | All correct | Test Brier score | Median response | Total tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| qwen2.5-coder:0.5b | 2/4 | 4/8 | 0.198 | 0.239 s | 576 |
| qwen2.5-coder:1.5b | 1/4 | 2/8 | 0.194 | 0.460 s | 564 |

Both had zero API charges. These eight-question results cannot establish
which model performs better on new schemas. In the 1.5B run, several outputs
queried a nonexistent `schema` table. The 0.5B run made aggregation and
grouping errors. A previous fixture incorrectly marked one customer-count
query correct because its rows did not vary enough. The table uses the
corrected fixture. There was no energy measurement. Four test cases cannot
establish calibrated confidence.
