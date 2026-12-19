# Network Cable / Road Planner

An end-to-end Python college miniproject for planning a minimum-cost network
with **Prim's** and **Kruskal's** algorithms. It combines a Tkinter desktop UI,
Matplotlib graph drawing, JSON/CSV storage, PostgreSQL-backed graph and run
history, benchmarking, and educational step logs.

## Features

- Add/delete named nodes and weighted edges.
- Click-to-place nodes or enter a node and use Euclidean distance.
- Reject self-loops, zero/negative/non-finite weights, and unknown nodes.
- Keep only the cheapest parallel edge.
- Run Prim or Kruskal and display a minimum spanning forest for disconnected graphs.
- Optional forbidden edges and terrain penalty multipliers.
- Step-by-step consider/accept/reject animation.
- Side-by-side Prim/Kruskal cost, runtime, edge, heap, and Union-Find comparison.
- Seeded random graph generator.
- Cable and Road Planning cost domains.
- Full-mesh savings report.
- JSON/CSV import/export, SQLite desktop history, PNG/PDF export.
- PostgreSQL persistence for locations, connections, and algorithm run history.
- Benchmark chart data and an in-app benchmark summary.

## Project structure

```text
mst-planner/
  main.py
  web_app.py
  Dockerfile compose.yaml prometheus.yml
  core/
    graph.py generator.py kruskal.py prim.py union_find.py
  analysis/
    benchmark.py metrics.py
  data/
    storage.py postgres_storage.py samples/
  ui/
    main_window.py canvas.py controls.py animation.py
  tests/
  docs/
  requirements.txt
```

## Setup

Python 3.10+ is required. The GUI needs a desktop Tk/Tcl installation.

```bash
python -m pip install -r requirements.txt
python main.py
```

For a headless console demonstration:

```bash
python main.py --console
```

For the complete local website, PostgreSQL, and Prometheus stack:

```bash
docker compose up --build -d
```

Open `http://localhost:18765` for the sign-in entrance and user workspace,
`http://localhost:19090` for Prometheus, or `http://localhost:18765/metrics` for
the raw scrape output. The site includes Planner, Dashboard, Run History, About,
API Reference, and Monitoring pages. The browser app uses the same graph and
MST implementations as the desktop GUI.

Docker Compose publishes app and monitoring ports on localhost only. Compose
uses port 18765 by default to avoid colliding with the standalone Python server
on port 8765; override `PLANNER_PORT` or `PROMETHEUS_PORT` if needed.

Local demo credentials are `demo@planner.local` / `planner-demo`. Set
`DEMO_LOGIN_EMAIL` and `DEMO_LOGIN_PASSWORD` to override them. The demo login
uses expiring in-memory sessions; accounts share the same planner workspace.
It is for localhost demonstrations, not production authentication.

PostgreSQL stores the current graph and every algorithm run in a named Docker
volume; Prometheus keeps seven days of metrics in a second named volume. Stop
the services with `docker compose down`; data is preserved. To delete all
stored data, use `docker compose down -v`.

The database listens only on `127.0.0.1:5433`. The development-only default
password in `compose.yaml` is `planner_dev_only`; configure
`POSTGRES_PASSWORD` for a non-demo deployment. The schema is initialized
automatically when the browser server starts. Prometheus scrapes request
counts/latency, algorithm runs, graph size, and PostgreSQL availability.

To run only PostgreSQL and use the Python server directly:

```bash
docker compose up -d db
python web_app.py
```

In this mode, open `http://localhost:8765`; Prometheus is not started. The
PostgreSQL tables are `planner_nodes`, `planner_edges`, and `planner_runs`.
When using a custom database password in host mode, set `DATABASE_URL` to the
matching local PostgreSQL connection string before starting `web_app.py`.
The planner supports graph editing, domain-cost inputs, Prim/Kruskal runs and
comparison, random graphs, JSON/CSV import/export, benchmarking, and persisted
run history.

## Deploy to Vercel

The browser planner can run on Vercel as a Python serverless application. The
Tkinter desktop UI, Docker Compose PostgreSQL service, and Prometheus server
remain local-only. Vercel does not provide persistent local disks or a
long-running Prometheus service, so use a hosted PostgreSQL provider and its
connection URL (prefer its serverless/pooled URL when available and require
TLS).

With any of the four deployment settings below missing, the Vercel site serves
a public, read-only static preview of the CLRS graph and its minimum spanning
tree. No database or login is needed for this preview; planner API requests are
disabled. The root and login URLs redirect to `/planner`; the preview also has
static Dashboard, Run History, About, API Reference, and Monitoring pages. Add
all four settings and redeploy to switch to the interactive, authenticated
planner with PostgreSQL persistence.

1. Create a PostgreSQL database with a provider reachable from Vercel. The app
   creates its schema and seeds the CLRS sample graph on the first request.
2. Import this repository into Vercel, using the repository root as the project
   root and the default Python build settings. The Vercel entry point and
   function configuration are in `app.py`, `pyproject.toml`, and `vercel.json`.
3. Add these environment variables in the Vercel project settings for
   **Production**, **Preview**, and **Development** as needed:

   | Variable | Value |
   | --- | --- |
   | `DATABASE_URL` | Hosted PostgreSQL connection URL, including any required TLS options |
   | `DEMO_LOGIN_EMAIL` | The sign-in email to use for this deployment |
   | `DEMO_LOGIN_PASSWORD` | A strong, unique password for this deployment |
   | `SESSION_SECRET` | A randomly generated secret with at least 32 bytes |

   Generate a secret with `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
   Do not use the local demo credentials or commit these values to the
   repository.
4. Deploy from the Vercel dashboard or run `npx vercel` and follow its prompts.
   Visit the deployed URL and sign in with the configured email and password.
   `/api/health` checks PostgreSQL connectivity and `/metrics` exposes
   best-effort per-instance metrics.

Vercel uses an expiring signed session cookie so authentication survives
requests handled by different serverless instances. Signing out clears the
browser cookie; as with other stateless sessions, changing `SESSION_SECRET`
invalidates all existing sessions. This project currently has one configured
login and one shared planner graph/run history, not per-user accounts or
workspaces. Protect the Vercel project and database accordingly. Metrics are
in-memory per warm function instance and are not a durable replacement for
the local Prometheus stack.

Run tests:

```bash
python -m pytest -q
```

To include the live PostgreSQL integration test, first create a disposable
planner test database:

```bash
docker exec mst-planner-postgres createdb -U planner planner_test
PLANNER_TEST_DATABASE_URL=postgresql://planner:planner_dev_only@127.0.0.1:5433/planner_test python -m pytest -q
```

## Basic usage

1. Enter a node name and click the graph canvas to place it.
2. Select endpoints by entering their names and using **Add Edge**:
   - Check **Use Euclidean distance** to calculate a weight.
   - Uncheck it to enter a custom weight.
3. Choose a Prim start node if required.
4. Run Prim or Kruskal.
5. Use Next/Previous/Play/Pause to inspect every algorithm step.
6. Compare both algorithms or generate a random graph.
7. Export JSON, CSV, PNG, or PDF using the File / Tools panel.

The CLRS sample is in `data/samples/clrs.json` and `clrs.csv`; both represent
the textbook graph with minimum cost **37**.

## Screenshots

`[Screenshot placeholder: node and edge editing]`

`[Screenshot placeholder: highlighted MST and selected-edge table]`

`[Screenshot placeholder: Prim vs Kruskal comparison]`

## Limits

- Tkinter, Tk/Matplotlib, and a desktop display are required for GUI mode.
- Benchmark measurements are machine-dependent.
- CSV files store edge endpoints and cannot preserve isolated-node coordinates.
- The PDF export saves the Matplotlib graph view; it is a graph report rather
  than a full document PDF.
- NetworkX is not used by production algorithms; it is used only for tests.
- For graphs of 500+ nodes, use the benchmark mode and avoid repeated full-screen
  redraw operations.
