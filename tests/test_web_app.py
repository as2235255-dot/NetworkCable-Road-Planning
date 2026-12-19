import json
from collections.abc import Iterator
from http.server import ThreadingHTTPServer
from io import BytesIO
from threading import Thread
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.request import (
    HTTPCookieProcessor,
    Request,
    build_opener,
    urlopen,
)

import pytest

from core.algorithms import AlgorithmResult
from core.graph import Graph, Node
from main import application as vercel_app
from web_app import (
    DEMO_LOGIN_EMAIL,
    DEMO_LOGIN_PASSWORD,
    METRICS,
    DemoLoginSessions,
    PlannerHandler,
)


class FakeStore:
    def __init__(self) -> None:
        self.graph = Graph([Node("A"), Node("B")])
        self.graph.add_edge("A", "B", 2)
        self.runs: list[dict[str, object]] = []

    def ping(self) -> bool:
        return True

    def load_graph(self) -> Graph:
        return self.graph

    def save_graph(self, graph: Graph) -> None:
        self.graph = graph

    def record_run(
        self,
        algorithm: str,
        graph: Graph,
        result: AlgorithmResult,
        start_node: str | None = None,
    ) -> int:
        run_id = len(self.runs) + 1
        self.runs.append({"id": run_id, "algorithm": algorithm, "total_cost": 2})
        return run_id

    def recent_runs(self, limit: int = 20) -> list[dict[str, object]]:
        return self.runs[-limit:][::-1]


@pytest.fixture
def web_server(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setattr(PlannerHandler, "store", FakeStore())
    server = ThreadingHTTPServer(("127.0.0.1", 0), PlannerHandler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def authenticated_opener(web_server: str):
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    request = Request(
        f"{web_server}/api/login",
        data=json.dumps(
            {"email": DEMO_LOGIN_EMAIL, "password": DEMO_LOGIN_PASSWORD}
        ).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(request) as response:
        assert json.loads(response.read())["authenticated"] is True
    return opener


def test_login_is_the_entrance_and_protects_pages_and_data(web_server: str) -> None:
    with urlopen(f"{web_server}/") as response:
        assert response.geturl().endswith("/")
        assert "Welcome back" in response.read().decode()

    with urlopen(f"{web_server}/planner") as response:
        assert response.geturl().endswith("/login")

    with pytest.raises(HTTPError) as error:
        urlopen(f"{web_server}/api/graph")
    assert error.value.code == 401

    opener = authenticated_opener(web_server)
    with opener.open(f"{web_server}/") as response:
        assert response.geturl().endswith("/dashboard")


def test_static_pages_and_planner_are_served_after_login(web_server: str) -> None:
    opener = authenticated_opener(web_server)
    for path in (
        "/planner",
        "/dashboard",
        "/welcome",
        "/history",
        "/about",
        "/api-docs",
        "/monitoring",
    ):
        with opener.open(f"{web_server}{path}") as response:
            page = response.read().decode()
            assert response.status == 200
            assert "Network Cable / Road Planner" in page
            assert "site-nav" in page


def test_login_rejects_bad_credentials_and_logout_revokes_session(web_server: str) -> None:
    request = Request(
        f"{web_server}/api/login",
        data=json.dumps({"email": DEMO_LOGIN_EMAIL, "password": "incorrect"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with pytest.raises(HTTPError) as error:
        urlopen(request)
    assert error.value.code == 401

    opener = authenticated_opener(web_server)
    logout = Request(
        f"{web_server}/api/logout",
        data=b"{}",
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(logout) as response:
        assert json.loads(response.read())["authenticated"] is False
    with pytest.raises(HTTPError) as error:
        opener.open(f"{web_server}/api/graph")
    assert error.value.code == 401


def test_prometheus_endpoint_reports_database_graph_and_http_metrics(web_server: str) -> None:
    opener = authenticated_opener(web_server)
    with urlopen(f"{web_server}/api/health") as response:
        assert response.status == 200
    with opener.open(f"{web_server}/api/graph") as response:
        assert response.status == 200
    with urlopen(f"{web_server}/metrics") as response:
        metrics = response.read().decode()
        assert response.headers["Content-Type"].startswith("text/plain; version=0.0.4")

    assert "planner_database_up 1" in metrics
    assert "planner_graph_nodes 2" in metrics
    assert "planner_graph_edges 1" in metrics
    assert 'planner_http_requests_total{method="GET",route="/api/health",status="200"}' in metrics
    assert "planner_http_request_duration_seconds_bucket" in metrics


def test_algorithm_api_persists_run_and_updates_metrics(web_server: str) -> None:
    opener = authenticated_opener(web_server)
    request = Request(
        f"{web_server}/api/run",
        data=json.dumps({"algorithm": "kruskal"}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(request) as response:
        result = json.loads(response.read())

    assert result["run_id"] == 1
    assert result["total_cost"] == 2
    with opener.open(f"{web_server}/api/history?limit=1") as response:
        history = json.loads(response.read())
    assert history[0]["algorithm"] == "Kruskal"

    metrics = METRICS.render()
    assert 'planner_algorithm_runs_total{algorithm="Kruskal"}' in metrics


def test_signed_sessions_work_across_workers_and_reject_tampering() -> None:
    first_worker = DemoLoginSessions("a" * 32)
    second_worker = DemoLoginSessions("a" * 32)

    token = first_worker.create("planner@example.com")

    assert second_worker.get_email(token) == "planner@example.com"
    assert second_worker.get_email(token + "tampered") is None


def test_vercel_wsgi_entrypoint_serves_login_and_authenticated_pages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(PlannerHandler, "store", FakeStore())
    monkeypatch.setenv("DATABASE_URL", "postgresql://test.invalid/planner")
    monkeypatch.setenv("DEMO_LOGIN_EMAIL", DEMO_LOGIN_EMAIL)
    monkeypatch.setenv("DEMO_LOGIN_PASSWORD", DEMO_LOGIN_PASSWORD)
    monkeypatch.setenv("SESSION_SECRET", "test-session-secret-with-32-bytes!!")

    def request(path: str, method: str = "GET", body: bytes = b"", cookie: str = ""):
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": "",
            "CONTENT_LENGTH": str(len(body)),
            "CONTENT_TYPE": "application/json",
            "HTTP_COOKIE": cookie,
            "wsgi.input": BytesIO(body),
        }
        status = ""
        headers: list[tuple[str, str]] = []

        def start_response(
            response_status: str, response_headers: list[tuple[str, str]]
        ) -> None:
            nonlocal status, headers
            status = response_status
            headers = response_headers

        response_body = b"".join(vercel_app(environ, start_response))
        return status, headers, response_body

    login_status, login_headers, _ = request(
        "/api/login",
        "POST",
        json.dumps(
            {"email": DEMO_LOGIN_EMAIL, "password": DEMO_LOGIN_PASSWORD}
        ).encode(),
    )
    cookie_header = next(
        value
        for name, value in login_headers
        if name == "Set-Cookie"
    )
    cookie = cookie_header.split(";", 1)[0]

    planner_status, _, planner_body = request("/planner", cookie=cookie)
    assert login_status.startswith("200 ")
    assert planner_status.startswith("200 ")
    assert b"Network Cable / Road Planner" in planner_body


def test_vercel_serves_read_only_static_demo_without_deployment_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(PlannerHandler, "store", None)
    for name in (
        "DATABASE_URL",
        "DEMO_LOGIN_EMAIL",
        "DEMO_LOGIN_PASSWORD",
        "SESSION_SECRET",
    ):
        monkeypatch.delenv(name, raising=False)

    def request(path: str, method: str = "GET"):
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "CONTENT_LENGTH": "0",
            "wsgi.input": BytesIO(),
        }
        status = ""
        headers: list[tuple[str, str]] = []

        def start_response(
            response_status: str, response_headers: list[tuple[str, str]]
        ) -> None:
            nonlocal status, headers
            status = response_status
            headers = response_headers

        body = b"".join(vercel_app(environ, start_response))
        return status, headers, body

    redirect_status, redirect_headers, _ = request("/")
    assert redirect_status == "302 Found"
    assert ("Location", "/planner") in redirect_headers

    planner_status, _, planner_body = request("/planner")
    assert planner_status == "200 OK"
    assert b"Static demo mode" in planner_body
    assert b"total cost 37" in planner_body
    assert b'href="/dashboard"' in planner_body

    api_status, _, api_body = request("/api/health")
    assert api_status == "503 Service Unavailable"
    assert b"Interactive planner APIs are disabled" in api_body
