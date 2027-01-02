"""Lightweight read-only HTTP API serving FinOpsFlow dbt views from DuckDB.

Connects to finopsflow.duckdb using short-lived read_only=True connections so
multiple local processes can inspect curated dbt views without holding write
locks. Uses only the Python standard library alongside duckdb.

Usage:
    python dashboard/api_server.py --self-test
    python dashboard/api_server.py --port 8000
"""

from __future__ import annotations

import argparse
import datetime as dt
import decimal
import json
import mimetypes
import threading
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import duckdb

DASHBOARD_DIR = Path(__file__).resolve().parent
REPO_ROOT = DASHBOARD_DIR.parent
DB_PATH = REPO_ROOT / "finopsflow.duckdb"


def _json_default(value: object) -> object:
    if isinstance(value, (dt.date, dt.datetime)):
        return value.isoformat()
    if isinstance(value, decimal.Decimal):
        return float(value)
    return str(value)


def _query_dicts(sql: str, params: list[object] | None = None) -> list[dict[str, object]]:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        cursor = con.execute(sql, params or [])
        cols = [desc[0] for desc in cursor.description]
        return [dict(zip(cols, row)) for row in cursor.fetchall()]
    finally:
        con.close()


def fetch_health() -> dict[str, object]:
    con = duckdb.connect(str(DB_PATH), read_only=True)
    try:
        objects = [row[0] for row in con.execute("SHOW TABLES").fetchall()]
        counts = {}
        for name in (
            "stg_focus_billing",
            "stg_dau_daily",
            "mart_unit_economics",
            "vw_bu_unit_economics_summary",
            "kpi_anomalies",
        ):
            if name in objects:
                counts[name] = con.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
    finally:
        con.close()
    return {
        "status": "ok",
        "database": DB_PATH.name,
        "read_only": True,
        "object_count": len(objects),
        "row_counts": counts,
    }


def fetch_summary() -> list[dict[str, object]]:
    return _query_dicts(
        """
        SELECT *
        FROM vw_bu_unit_economics_summary
        ORDER BY total_fully_loaded_cost DESC
        """
    )


def fetch_daily(business_unit: str | None = None) -> list[dict[str, object]]:
    if business_unit:
        return _query_dicts(
            """
            SELECT *
            FROM mart_unit_economics
            WHERE BusinessUnit = ?
            ORDER BY activity_date, BusinessUnit
            """,
            [business_unit],
        )
    return _query_dicts(
        """
        SELECT *
        FROM mart_unit_economics
        ORDER BY activity_date, BusinessUnit
        """
    )


def fetch_providers() -> list[dict[str, object]]:
    return _query_dicts(
        """
        SELECT
            CAST(DATE_TRUNC('month', ChargePeriodStart) AS DATE) AS month,
            ProviderName,
            COUNT(*) AS line_items,
            ROUND(SUM(EffectiveCost), 2) AS effective_cost_usd
        FROM stg_focus_billing
        GROUP BY 1, 2
        ORDER BY 1, 2
        """
    )


def fetch_categories() -> list[dict[str, object]]:
    return _query_dicts(
        """
        SELECT
            BusinessUnit,
            ServiceCategory,
            ROUND(SUM(EffectiveCost), 2) AS effective_cost_usd
        FROM stg_focus_billing
        GROUP BY 1, 2
        ORDER BY 1, 3 DESC
        """
    )


def fetch_anomalies() -> list[dict[str, object]]:
    return _query_dicts("SELECT * FROM kpi_anomalies")


class FinOpsAPIHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, payload: object, status: int = 200) -> None:
        body = json.dumps(payload, default=_json_default).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _serve_static(self, req_path: str) -> None:
        rel = "index.html" if req_path in ("", "/") else req_path.lstrip("/")
        candidate = (DASHBOARD_DIR / rel).resolve()
        if not candidate.is_relative_to(DASHBOARD_DIR.resolve()) or not candidate.is_file():
            if req_path in ("", "/"):
                self._send_json(
                    {
                        "message": "FinOpsFlow API ready (React UI added in Commit 6/10).",
                        "endpoints": [
                            "/api/health",
                            "/api/summary",
                            "/api/daily",
                            "/api/daily?bu=Premium-SaaS",
                            "/api/providers",
                            "/api/categories",
                            "/api/anomalies",
                        ],
                    }
                )
                return
            self._send_json({"error": "Not found"}, status=404)
            return

        data = candidate.read_bytes()
        ctype, _ = mimetypes.guess_type(str(candidate))
        self.send_response(200)
        self.send_header("Content-Type", ctype or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        parsed = urllib.parse.urlparse(self.path)
        route = parsed.path
        params = urllib.parse.parse_qs(parsed.query)

        try:
            if route == "/api/health":
                self._send_json(fetch_health())
            elif route == "/api/summary":
                self._send_json(fetch_summary())
            elif route == "/api/daily":
                bu = params.get("bu", [None])[0]
                self._send_json(fetch_daily(bu))
            elif route == "/api/providers":
                self._send_json(fetch_providers())
            elif route == "/api/categories":
                self._send_json(fetch_categories())
            elif route == "/api/anomalies":
                self._send_json(fetch_anomalies())
            else:
                self._serve_static(route)
        except Exception as exc:
            self._send_json({"error": str(exc)}, status=500)


def run_self_test() -> None:
    server = ThreadingHTTPServer(("127.0.0.1", 0), FinOpsAPIHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        checks = [
            ("/api/health", lambda d: d["status"] == "ok" and d["row_counts"]["mart_unit_economics"] == 270),
            ("/api/summary", lambda d: isinstance(d, list) and len(d) == 3),
            ("/api/daily", lambda d: isinstance(d, list) and len(d) == 270),
            ("/api/daily?bu=Premium-SaaS", lambda d: isinstance(d, list) and len(d) == 90),
            ("/api/providers", lambda d: isinstance(d, list) and len(d) == 6),
            ("/api/categories", lambda d: isinstance(d, list) and len(d) == 20),
            ("/api/anomalies", lambda d: isinstance(d, list) and len(d) == 5),
        ]
        for path, validator in checks:
            with urllib.request.urlopen(base + path, timeout=10) as resp:
                assert resp.status == 200, f"{path} returned {resp.status}"
                data = json.loads(resp.read().decode("utf-8"))
                assert validator(data), f"{path} failed validation: {str(data)[:160]}"
                size = len(data) if isinstance(data, list) else data["row_counts"]
                print(f"OK {path} -> {size}")
    finally:
        server.shutdown()
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="FinOpsFlow read-only DuckDB API server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--self-test", action="store_true", help="Verify all API routes and exit")
    args = parser.parse_args()

    if args.self_test:
        run_self_test()
        return

    server = ThreadingHTTPServer((args.host, args.port), FinOpsAPIHandler)
    print(f"Serving FinOpsFlow API on http://{args.host}:{args.port} (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()