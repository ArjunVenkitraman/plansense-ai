"""Who may do what. The API decides, not a hidden button."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.seed import DEVELOPER, MANAGER, TESTER
from tests.conftest import PDF, sign_in, upload

# Every address that works without signing in. Think twice before adding one.
OPEN_TO_EVERYBODY = {
    "/api/v1/health",
    "/api/v1/health/ready",
    "/api/v1/auth/sign-up",
    "/api/v1/auth/sign-in",
    "/api/v1/auth/sign-out",
    "/api/v1/auth/refresh",
    "/api/v1/auth/forgot-password",
    "/api/v1/auth/reset-password",
    "/api/v1/auth/invite",
    "/api/v1/auth/join",
}


def test_everything_else_needs_a_signed_in_person(visitor: TestClient) -> None:
    """Fails when a new route forgets to ask who is there."""
    checked = 0
    for path, methods in app.openapi()["paths"].items():
        if path in OPEN_TO_EVERYBODY:
            continue
        url = path
        for name in ("project_id", "document_id", "invite_id"):
            url = url.replace(f"{{{name}}}", "00000000-0000-0000-0000-000000000000")
        for method in methods:
            response = visitor.request(method, url)
            assert response.status_code == 401, f"{method} {path}"
            checked += 1
    assert checked >= 9


@pytest.mark.parametrize("email", [DEVELOPER, TESTER])
def test_a_team_member_can_look_but_not_change(client: TestClient, email: str) -> None:
    project = upload(client).json()
    sign_in(client, email)

    assert client.get(f"/api/v1/projects/{project['id']}").status_code == 200
    assert len(client.get("/api/v1/projects").json()) == 1
    assert len(client.get("/api/v1/team").json()) == 3

    replace = client.post(
        f"/api/v1/projects/{project['id']}/documents", files={"file": ("srs.pdf", PDF)}
    )
    invite = client.post(
        "/api/v1/team/invites", json={"email": "new@example.com", "role": "manager"}
    )
    refused = [upload(client), replace, invite, client.get("/api/v1/team/invites")]
    for response in refused:
        assert response.status_code == 403
        assert response.json() == {"detail": "Only a manager can do this."}
    assert len(client.get("/api/v1/projects").json()) == 1


def test_another_company_sees_nothing(client: TestClient) -> None:
    project = upload(client).json()
    client.cookies.clear()
    client.post(
        "/api/v1/auth/sign-up",
        json={
            "name": "Anita",
            "company": "Other",
            "email": "anita@example.com",
            "password": "coffee at the station",
        },
    )

    assert client.get("/api/v1/projects").json() == []
    assert client.get(f"/api/v1/projects/{project['id']}").status_code == 404
    sections = f"/api/v1/documents/{project['document']['id']}/sections"
    assert client.get(sections).status_code == 404
    assert [person["name"] for person in client.get("/api/v1/team").json()] == ["Anita"]


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
def test_another_website_cannot_use_your_cookies(client: TestClient, site: str) -> None:
    client.headers["sec-fetch-site"] = site

    assert client.post("/api/v1/auth/sign-out").status_code == 403
    assert upload(client).status_code == 403


def test_our_own_page_can(client: TestClient) -> None:
    client.headers["sec-fetch-site"] = "same-origin"

    assert upload(client).status_code == 201
    assert sign_in(client, MANAGER).status_code == 200
