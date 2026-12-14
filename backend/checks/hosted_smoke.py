"""Verify the deployed browser-facing API with a disposable account."""

import argparse
from uuid import uuid4

import httpx


def run(origin: str) -> None:
    credentials = {"email": f"interview-smoke-{uuid4().hex}@example.com", "password": uuid4().hex}
    with httpx.Client(base_url=origin + "/api/", headers={"Origin": origin}, timeout=30) as client:
        def call(method: str, path: str, status: int, **options) -> httpx.Response:
            response = client.request(method, path, **options)
            if response.status_code != status:
                raise RuntimeError(f"{method} {path} returned {response.status_code}, expected {status}")
            return response

        ready = call("GET", "health/ready", 200).json()
        if ready.get("source") != "mock":
            raise RuntimeError("Use a Demo mode deployment for this disposable flow.")
        call("POST", "auth/refresh", 401)
        call("POST", "auth/register", 202, json={**credentials, "name": "Deployment smoke check"})
        signed_in = call("POST", "auth/login", 200, json=credentials).json()
        client.headers["Authorization"] = "Bearer " + signed_in["access_token"]
        try:
            refreshed = call("POST", "auth/refresh", 200).json()
            assert refreshed["access_token"] and refreshed["user"]["email"] == credentials["email"]
            client.headers["Authorization"] = "Bearer " + refreshed["access_token"]

            created = call("POST", "interviews/create", 201, json={
                "role": "Python", "level": "Entry", "difficulty": "Medium",
                "duration": 10, "interviewer_persona_id": "maya",
            }).json()
            path = "interviews/" + created["id"]
            question = call("POST", path + "/start", 200).json()["current_question"]
            call("POST", path + "/answer", 200, json={
                "question_id": question["id"], "turn_id": str(uuid4()),
                "text": "I wrote a Python data import and added checks for missing CSV headers.",
            })
            call("POST", path + "/complete", 200)
            report = "reports/" + created["id"]
            result = call("GET", report, 200).json()
            assert result["source"] == "mock" and result["answered_questions"] == 1
            pdf = call("GET", report + "/pdf", 200)
            assert pdf.headers["content-type"].startswith("application/pdf") and pdf.content.startswith(b"%PDF-")
            print("Session refresh, interview, Demo mode feedback, and PDF verified.")
        finally:
            call("DELETE", "auth/me", 204, json={"password": credentials["password"]})
            print("Disposable account deleted.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontend_origin", help="HTTPS origin of the Vercel frontend")
    args = parser.parse_args()
    url = httpx.URL(args.frontend_origin)
    if url.scheme != "https" or not url.host or url.path not in {"", "/"} or url.query or url.fragment or url.userinfo:
        parser.error("Pass the HTTPS frontend origin without a page, query, or credentials.")
    try:
        run(str(url).rstrip("/"))
    except (AssertionError, RuntimeError, ValueError, httpx.HTTPError) as error:
        message = str(error) if isinstance(error, RuntimeError) else type(error).__name__
        print("Hosted verification could not complete:", message)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
