from uuid import uuid4


def account(client, name="Ada"):
    email = f"{uuid4().hex}@example.com"
    password = "long-test-password"
    response = client.post("/auth/register", json={"email": email, "password": password, "name": name})
    assert response.status_code == 202, response.text
    response = client.post("/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return response, email, password


def token(response):
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def test_profile_and_rotation(client):
    response, email, password = account(client)
    first_cookie = response.cookies["interview_refresh"]
    assert "HttpOnly" in response.headers["set-cookie"]
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me", headers=token(response)).json()["email"] == email
    assert client.patch("/auth/me", headers=token(response), json={"name": "Updated"}).json()["name"] == "Updated"
    refreshed = client.post("/auth/refresh")
    assert refreshed.status_code == 200
    assert refreshed.cookies["interview_refresh"] != first_cookie
    client.cookies.set("interview_refresh", first_cookie, domain="testserver.local", path="/auth")
    assert client.post("/auth/refresh").status_code == 401
    assert client.post("/auth/login", json={"email": email, "password": password}).status_code == 200
    assert client.post("/auth/logout").status_code == 204
    assert client.post("/auth/refresh").status_code == 401


def test_login_validation(client):
    _, email, password = account(client)
    assert client.post("/auth/login", json={"email": email, "password": "wrong-password"}).status_code == 401
    assert client.post("/auth/register", json={"email": "invalid", "password": password, "name": "Another"}).status_code == 422
    assert client.post("/auth/refresh", headers={"origin": "https://untrusted.example"}).status_code == 403


def test_signup_does_not_signal_email_existence_or_change_existing_credentials(client):
    email = f"{uuid4().hex}@example.com"
    first = client.post("/auth/register", json={"email": email, "password": "original-password", "name": "Original"})
    duplicate = client.post("/auth/register", json={
        "email": email.upper(), "password": "different-password", "name": "Another",
    })
    assert first.status_code == duplicate.status_code == 202
    assert first.content == duplicate.content
    assert "set-cookie" not in first.headers and "set-cookie" not in duplicate.headers
    assert "access_token" not in first.json()
    assert client.post("/auth/login", json={"email": email, "password": "different-password"}).status_code == 401
    original = client.post("/auth/login", json={"email": email, "password": "original-password"})
    assert original.status_code == 200 and original.json()["user"]["name"] == "Original"
