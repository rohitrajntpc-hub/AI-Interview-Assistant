import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_fly_backend_port_health_and_vercel_routes_match(client):
    backend = ROOT / "backend"
    fly = tomllib.loads((backend / "fly.toml").read_text(encoding="utf-8"))
    dockerfile = (backend / "Dockerfile").read_text(encoding="utf-8")
    listen_port = re.search(r"\$\{PORT:-(\d+)\}", dockerfile)
    assert listen_port is not None
    assert int(listen_port[1]) == int(fly["env"]["PORT"]) == fly["http_service"]["internal_port"]

    readiness, = fly["http_service"]["checks"]
    response = client.request(readiness["method"], readiness["path"])
    assert response.status_code == 200
    assert response.json()["status"] == "ok" and response.json()["source"] == "mock"

    config = json.loads((ROOT / "frontend" / "vercel.json").read_text(encoding="utf-8"))
    assert config["rewrites"][0] == {
        "source": "/api/:path*",
        "destination": f"https://{fly['app']}.fly.dev/:path*",
    }
    assert config["rewrites"][-1]["destination"] == "/index.html"
