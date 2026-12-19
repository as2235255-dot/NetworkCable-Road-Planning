"""WSGI entry point for deploying the planner to Vercel."""

from __future__ import annotations

from email.message import Message
from http import HTTPStatus
from io import BytesIO
import json
import os
from threading import Lock
from time import perf_counter
from typing import Any

import psycopg

from web_app import LOGIN_SESSIONS, PlannerHandler, initialize_store

_initialization_lock = Lock()
_REQUIRED_SETTINGS = (
    "DATABASE_URL",
    "DEMO_LOGIN_EMAIL",
    "DEMO_LOGIN_PASSWORD",
    "SESSION_SECRET",
)
_STATIC_DEMO_PATHS = {
    "/",
    "/login",
    "/welcome",
    "/dashboard",
    "/planner",
    "/history",
    "/about",
    "/api-docs",
    "/monitoring",
}

STATIC_DEMO_PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Network Planner · Static Demo</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101018;color:#eeeaf7;
font:16px system-ui,sans-serif;line-height:1.55}
main{max-width:1050px;margin:0 auto;padding:32px 20px}
.eyebrow{color:#c4a9ff;text-transform:uppercase;letter-spacing:.12em;font-size:.8rem}
h1,h2{line-height:1.2}h1{font-size:clamp(2rem,5vw,3.2rem);margin:.3em 0}
h2{color:#d9ccff}.muted{color:#b5aac6}
.site-nav{display:flex;flex-wrap:wrap;gap:8px;margin:14px 0 24px}
.site-nav a{color:#fff;background:#30234a;padding:8px 12px;border-radius:6px;
text-decoration:none}.site-nav a[aria-current="page"]{background:#6544a6}
.notice,.panel{background:#191923;border:1px solid #514176;border-radius:12px;
padding:20px;margin:18px 0}
.notice{border-color:#a78347;background:#292217}
.page[hidden]{display:none}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:14px}
.metric{font-size:1.8rem;font-weight:700;color:#d9ccff}
.graph{width:100%;height:auto;background:#111119;border-radius:8px}
.edge{stroke:#655d70;stroke-width:3}.tree{stroke:#a78bfa;stroke-width:6}
.weight{fill:#eeeaf7;font-size:14px;text-anchor:middle}
.node{fill:#6544a6;stroke:#e8ddff;stroke-width:2}
.node-label{fill:white;font-size:13px;text-anchor:middle;dominant-baseline:middle}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px;
border-bottom:1px solid #383047}.tag{color:#c4a9ff}
footer{color:#b5aac6;margin:24px 0}
</style></head><body><main>
<p class="eyebrow">Network Cable / Road Planner</p>
<nav class="site-nav" aria-label="Main navigation">
<a href="/planner" data-nav="/planner">Planner</a>
<a href="/dashboard" data-nav="/dashboard">Dashboard</a>
<a href="/history" data-nav="/history">Run history</a>
<a href="/about" data-nav="/about">About</a>
<a href="/api-docs" data-nav="/api-docs">API reference</a>
<a href="/monitoring" data-nav="/monitoring">Monitoring</a>
</nav>
<aside class="notice"><strong>Static demo mode</strong><br>
This is a read-only sample preview. Add Vercel environment variables and
redeploy to enable the interactive planner, accounts, and saved history.</aside>
<section class="page" data-page="/planner">
<h1>Minimum-cost network demo</h1>
<p class="muted">A read-only preview of the CLRS sample graph. Both algorithms
find a minimum spanning tree with total cost 37.</p>
<section class="panel"><h2>Sample network</h2>
<svg class="graph" viewBox="0 0 760 390" role="img"
aria-label="Nine-node weighted graph with minimum spanning tree edges highlighted">
<g class="edge">
<line x1="90" y1="155" x2="225" y2="75"/><line x1="90" y1="155" x2="170" y2="290"/>
<line x1="225" y1="75" x2="385" y2="75"/><line x1="225" y1="75" x2="170" y2="290"/>
<line x1="385" y1="75" x2="535" y2="100"/><line x1="385" y1="75" x2="500" y2="275"/>
<line x1="385" y1="75" x2="350" y2="190"/><line x1="535" y1="100" x2="675" y2="205"/>
<line x1="535" y1="100" x2="500" y2="275"/><line x1="675" y1="205" x2="500" y2="275"/>
<line x1="500" y1="275" x2="350" y2="315"/><line x1="350" y1="315" x2="170" y2="290"/>
<line x1="350" y1="315" x2="350" y2="190"/><line x1="170" y1="290" x2="350" y2="190"/>
</g>
<g class="tree">
<line x1="90" y1="155" x2="225" y2="75"/><line x1="90" y1="155" x2="170" y2="290"/>
<line x1="385" y1="75" x2="535" y2="100"/><line x1="385" y1="75" x2="500" y2="275"/>
<line x1="385" y1="75" x2="350" y2="190"/><line x1="535" y1="100" x2="675" y2="205"/>
<line x1="500" y1="275" x2="350" y2="315"/><line x1="350" y1="315" x2="170" y2="290"/>
</g>
<g class="weight">
<text x="155" y="106">4</text><text x="117" y="228">8</text><text x="305" y="65">8</text>
<text x="190" y="193">11</text><text x="460" y="80">7</text><text x="450" y="172">4</text>
<text x="365" y="137">2</text><text x="610" y="145">9</text><text x="515" y="187">14</text>
<text x="585" y="247">10</text><text x="425" y="306">2</text><text x="260" y="310">1</text>
<text x="360" y="265">6</text><text x="260" y="234">7</text>
</g>
<g><circle class="node" cx="90" cy="155" r="20"/><circle class="node" cx="225" cy="75" r="20"/>
<circle class="node" cx="385" cy="75" r="20"/><circle class="node" cx="535" cy="100" r="20"/>
<circle class="node" cx="675" cy="205" r="20"/><circle class="node" cx="500" cy="275" r="20"/>
<circle class="node" cx="350" cy="315" r="20"/><circle class="node" cx="170" cy="290" r="20"/>
<circle class="node" cx="350" cy="190" r="20"/></g>
<g class="node-label"><text x="90" y="155">a</text><text x="225" y="75">b</text>
<text x="385" y="75">c</text><text x="535" y="100">d</text><text x="675" y="205">e</text>
<text x="500" y="275">f</text><text x="350" y="315">g</text><text x="170" y="290">h</text>
<text x="350" y="190">i</text></g></svg>
<p class="muted"><span class="tag">Purple edges</span> are the selected minimum spanning tree.</p>
</section>
<div class="grid"><section class="panel"><h2>Kruskal</h2>
<div class="metric">37</div><p class="muted">8 selected connections · 1 component</p>
</section><section class="panel"><h2>Prim</h2>
<div class="metric">37</div><p class="muted">8 selected connections · 1 component</p>
</section></div>
<section class="panel"><h2>Selected connections</h2>
<table><thead><tr><th>From</th><th>To</th><th>Weight</th></tr></thead><tbody>
<tr><td>a</td><td>b</td><td>4</td></tr><tr><td>a</td><td>h</td><td>8</td></tr>
<tr><td>h</td><td>g</td><td>1</td></tr><tr><td>g</td><td>f</td><td>2</td></tr>
<tr><td>f</td><td>c</td><td>4</td></tr><tr><td>c</td><td>i</td><td>2</td></tr>
<tr><td>c</td><td>d</td><td>7</td></tr><tr><td>d</td><td>e</td><td>9</td></tr>
</tbody></table></section>
</section>
<section class="page" data-page="/dashboard" hidden>
<h1>Dashboard</h1><p class="muted">Overview of the built-in sample network.</p>
<div class="grid">
<section class="panel"><h2>Locations</h2><div class="metric">9</div></section>
<section class="panel"><h2>Candidate connections</h2><div class="metric">14</div></section>
<section class="panel"><h2>Minimum network cost</h2><div class="metric">37</div></section>
<section class="panel"><h2>Components</h2><div class="metric">1</div></section>
</div><p class="muted">This preview uses sample data only; it has no account or database.</p>
</section>
<section class="page" data-page="/history" hidden>
<h1>Run history</h1><p class="muted">Example results for the CLRS sample graph.</p>
<section class="panel"><table><thead><tr><th>Algorithm</th><th>Cost</th>
<th>Selected connections</th><th>Status</th></tr></thead><tbody>
<tr><td>Kruskal</td><td>37</td><td>8</td><td>Sample result</td></tr>
<tr><td>Prim</td><td>37</td><td>8</td><td>Sample result</td></tr>
</tbody></table></section>
<p class="muted">Persistent run history becomes available after PostgreSQL is configured.</p>
</section>
<section class="page" data-page="/about" hidden>
<h1>About the planner</h1><section class="panel">
<h2>Minimum spanning trees</h2>
<p>Locations are vertices and candidate cable or road links are weighted edges.
Prim grows a tree from a starting location. Kruskal adds the least-cost links
that join separate components.</p>
<h2>Static preview</h2>
<p>The highlighted links form a minimum spanning tree with total cost 37.
This read-only preview needs no sign-in or database.</p></section>
</section>
<section class="page" data-page="/api-docs" hidden>
<h1>API reference</h1><section class="panel">
<p>The backend API is disabled in static demo mode. Configure the Vercel
environment and redeploy to enable authenticated planner requests.</p>
<table><thead><tr><th>Endpoint</th><th>Purpose</th></tr></thead><tbody>
<tr><td><code>GET /api/health</code></td><td>Database connectivity</td></tr>
<tr><td><code>GET /api/graph</code></td><td>Read saved network</td></tr>
<tr><td><code>POST /api/run</code></td><td>Run an algorithm and save its result</td></tr>
<tr><td><code>GET /api/history</code></td><td>Read saved algorithm runs</td></tr>
</tbody></table></section>
</section>
<section class="page" data-page="/monitoring" hidden>
<h1>Monitoring</h1><section class="panel">
<p>Monitoring metrics require the configured planner backend. No live requests
or database metrics are collected in this static preview.</p>
<p class="muted">The local Docker Compose setup includes Prometheus for full
monitoring.</p></section>
</section>
<footer>Preview data only. No account, database, or persistent storage is used.</footer>
<script>
const route=location.pathname;
document.querySelectorAll(".page").forEach(page=>page.hidden=page.dataset.page!==route);
document.querySelectorAll("[data-nav]").forEach(link=>{
  if(link.dataset.nav===route)link.setAttribute("aria-current","page");
});
</script>
</main></body></html>"""


class WSGIPlannerHandler(PlannerHandler):
    """Adapt the existing request handler to Vercel's WSGI interface."""

    def send_response(self, code: int, message: str | None = None) -> None:
        self._status_code = code

    def send_header(self, keyword: str, value: str) -> None:
        self._response_headers.append((keyword, value))

    def end_headers(self) -> None:
        pass


def _ensure_store() -> None:
    if PlannerHandler.store is not None:
        return

    missing = [name for name in _REQUIRED_SETTINGS if not os.getenv(name)]
    if missing:
        raise RuntimeError(
            "Set the required Vercel environment variables: " + ", ".join(missing)
        )
    secret = os.environ["SESSION_SECRET"]
    if len(secret.encode()) < 32:
        raise RuntimeError("SESSION_SECRET must contain at least 32 bytes.")

    with _initialization_lock:
        if PlannerHandler.store is None:
            LOGIN_SESSIONS.set_secret(secret)
            initialize_store(os.environ["DATABASE_URL"])


def _error_response(
    start_response: Any, status: HTTPStatus, message: str
) -> list[bytes]:
    body = json.dumps({"error": message}).encode()
    start_response(
        f"{status.value} {status.phrase}",
        [
            ("Content-Type", "application/json; charset=utf-8"),
            ("Content-Length", str(len(body))),
            ("X-Content-Type-Options", "nosniff"),
        ],
    )
    return [body]


def _static_demo_response(
    environ: dict[str, Any], start_response: Any
) -> list[bytes]:
    path = str(environ.get("PATH_INFO", "/"))
    if path in {"/", "/login", "/welcome"}:
        start_response(
            "302 Found",
            [
                ("Location", "/planner"),
                ("Content-Length", "0"),
                ("Cache-Control", "no-store"),
            ],
        )
        return [b""]
    if path in _STATIC_DEMO_PATHS:
        body = STATIC_DEMO_PAGE.encode()
        start_response(
            "200 OK",
            [
                ("Content-Type", "text/html; charset=utf-8"),
                ("Content-Length", str(len(body))),
                ("Cache-Control", "no-store"),
                ("X-Content-Type-Options", "nosniff"),
            ],
        )
        return [body]
    return _error_response(
        start_response,
        HTTPStatus.SERVICE_UNAVAILABLE,
        "Interactive planner APIs are disabled until deployment settings are configured.",
    )


def app(environ: dict[str, Any], start_response: Any) -> list[bytes]:
    """Dispatch a WSGI request through the existing planner HTTP routes."""
    method = str(environ.get("REQUEST_METHOD", "GET")).upper()
    if method not in {"GET", "POST"}:
        return _error_response(
            start_response, HTTPStatus.METHOD_NOT_ALLOWED, "Method not allowed."
        )

    if any(not os.getenv(name) for name in _REQUIRED_SETTINGS):
        if method == "GET":
            return _static_demo_response(environ, start_response)
        return _error_response(
            start_response,
            HTTPStatus.SERVICE_UNAVAILABLE,
            "Interactive planner APIs are disabled until deployment settings are configured.",
        )

    try:
        _ensure_store()
    except RuntimeError as error:
        return _error_response(
            start_response, HTTPStatus.SERVICE_UNAVAILABLE, str(error)
        )
    except psycopg.Error as error:
        print(f"[planner] PostgreSQL initialization failed: {error}")
        return _error_response(
            start_response,
            HTTPStatus.SERVICE_UNAVAILABLE,
            "PostgreSQL is unavailable. Check DATABASE_URL and the database provider.",
        )

    try:
        content_length = int(environ.get("CONTENT_LENGTH") or 0)
        if content_length < 0:
            raise ValueError
    except ValueError:
        return _error_response(
            start_response, HTTPStatus.BAD_REQUEST, "Invalid Content-Length."
        )

    headers = Message()
    headers["Content-Length"] = str(content_length)
    if environ.get("CONTENT_TYPE"):
        headers["Content-Type"] = str(environ["CONTENT_TYPE"])
    if environ.get("HTTP_COOKIE"):
        headers["Cookie"] = str(environ["HTTP_COOKIE"])
    body = b""
    if content_length <= 10_000_000:
        body = environ["wsgi.input"].read(content_length)

    handler = WSGIPlannerHandler.__new__(WSGIPlannerHandler)
    handler.command = method
    handler.path = str(environ.get("PATH_INFO", "/"))
    query = str(environ.get("QUERY_STRING", ""))
    if query:
        handler.path += "?" + query
    handler.headers = headers
    handler.rfile = BytesIO(body)
    handler.wfile = BytesIO()
    handler._request_started_at = perf_counter()
    handler._status_code = HTTPStatus.INTERNAL_SERVER_ERROR.value
    handler._response_headers = []

    if method == "GET":
        handler.do_GET()
    else:
        handler.do_POST()

    response_body = handler.wfile.getvalue()
    status = HTTPStatus(handler._status_code)
    start_response(
        f"{status.value} {status.phrase}",
        handler._response_headers,
    )
    return [response_body]
