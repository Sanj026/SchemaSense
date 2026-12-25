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
