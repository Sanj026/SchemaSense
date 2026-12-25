# Engineering and evaluation

SchemaSense connects a Streamlit interface to a FastAPI service. The service
inspects database metadata, asks a model for SQL, and returns query results
with explanations and chart suggestions.

## Local checks

Create a virtual environment, install requirements-dev.txt, and run
`python -m pytest -q`. Run `python -m app.services.evaluation` to see a
small execution comparison. Install requirements.txt for the full backend.
The synthetic demo is created in memory on first use.

## Safety

The query endpoint parses SQL and restricts it to a single query, uses
database read-only controls, and returns at most 1,000 rows. Use a dedicated
least-privilege database account. Parser checks cannot establish that
arbitrary database functions are harmless. Apply server-side timeouts and
resource limits appropriate to each database. Existing deployments must
review and revoke access to the legacy execute_readonly_query function.
A shared bearer key and a process-local registry support trusted single-operator use. Pools expire after 15 idle minutes on the next access. Capacity is 32. A production service needs per-user authorization, restricted connection destinations, and independent deployment testing.

## Evaluation limitations

The example compares ordered rows on one small database. Agreement can
occur for incorrect SQL, especially on empty or sparse data. Use multiple
seeded databases, explicit ordering where required, held-out questions and
execution timeouts for a credible semantic evaluation. Record model version,
latency, token usage and failures for each experiment. The example is a
smoke test and provides no estimate of real-world model accuracy.
