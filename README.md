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

For a local browser-based interface (also suitable for headless workspaces):

```bash
docker compose up -d db
python web_app.py
```

Then open `http://127.0.0.1:8765`. The server binds to loopback only and uses
the same core graph and MST implementations as the desktop GUI. PostgreSQL
stores graph edits and every algorithm run in a named Docker volume. Stop the
database with `docker compose down`; the volume preserves your data. To delete
all stored data, use `docker compose down -v`.

The local database listens only on `127.0.0.1:5433`. The development-only
default password in `compose.yaml` is `planner_dev_only`; change both
`POSTGRES_PASSWORD` and `DATABASE_URL` for a non-demo deployment. The schema
is initialized automatically when the browser server starts.

The PostgreSQL tables are `planner_nodes`, `planner_edges`, and `planner_runs`.
The browser UI supports creating/removing nodes and edges, domain-cost inputs,
Prim/Kruskal runs and comparison, random graphs, JSON/CSV import/export,
benchmarking, and persisted run history.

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
