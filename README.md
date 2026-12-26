# SchemaSense

**How small can a database be and still expose five different SQL mistakes?**

One local model answered “How many customers ordered more than once?” by counting people with unpaid orders. On our original fixture, both queries returned one. We nearly gave the model credit.

The [Counterexample Lab](docs/index.html) lets you change the orders and see when the answers diverge. Download the HTML file and open it in a browser, or choose **Counterexample lab** in Streamlit. No account, database server or model download is required for the standalone file.

![Query comparison and interactive map of all 1,287 datasets](docs/lab-preview.png)

We ran 12 SQL statements on each of 1,287 synthetic databases. **54 four-row datasets exposed all five errors. No smaller dataset did.** This minimum applies to the five selected query pairs and the stated domain. [See the method and results](docs/results.md).

## Query studio

Explore a database in plain English, inspect the generated SQL and run a bounded query. The FastAPI service supports a synthetic SQLite demo and SQLAlchemy connections. Streamlit provides query review, charts and CSV export.

## Try the offline demo

Use Python 3.12 and run the following from the repository root.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt -r requirements-frontend.txt
python -m pytest -q
SCHEMASENSE_OFFLINE=1 python -m uvicorn app.main:app --host 127.0.0.1
```

In another terminal run `.venv/bin/streamlit run app/frontend.py --server.address 127.0.0.1`. Choose **Use Demo Database** and ask “Average track duration” (195000 milliseconds), “How many artists are there?” (2), or “Show best artists” (requires clarification).

The offline grammar handles lists, counts and a few aggregates. For broader generation install `requirements.txt`, configure `OPENROUTER_API_KEY` and an `OPENROUTER_MODEL` ID ending in `:free`, then restart without offline mode. The application rejects paid model IDs. OpenRouter receives questions and schema information. Local Prem fallback may download weights. Provider availability and inference quality remain unverified.

## Evidence and limits

Run `python -m app.benchmark` for the [diagnostic study](docs/results.md). See [engineering notes](docs/engineering.md) for controls and limitations. PostgreSQL and MySQL have optional CI smoke tests. Use only trusted local clients and disposable data.

For private service access export the same random `SCHEMASENSE_API_KEY` to both processes. Remote API clients require a bearer token. The UI uses a shared service credential and must be protected separately. Keep the UI private. Use a single API worker for process-local connections.

## 🛡️ License
This project is for demonstration and internal use. See `LICENSE` for details (if applicable).
