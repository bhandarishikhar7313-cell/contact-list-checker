import pytest
from fastapi.testclient import TestClient

from main import MAX_BYTES, app

client = TestClient(app)


def post(text):
    return client.post("/api/check", content=text)


def test_checks_a_list():
    reply = post("Name,Email\nAsha,asha@acme.io\nRavi,ravi@gmial.com")
    data = reply.json()
    assert reply.status_code == 200
    assert (data["ready"], data["fix"], data["typos"]) == (1, 1, 1)
    assert data["views"]["fix"][0]["name"] == "Ravi"
    assert "ravi@gmail.com" in data["csv"]
    assert reply.headers["cache-control"] == "no-store"


def test_long_lists_show_200_but_download_all():
    data = post("Email\n" + "\n".join(f"p{i}@acme.io" for i in range(500))).json()
    assert data["total"] == 500 and len(data["views"]["all"]) == 200
    assert len(data["csv"].splitlines()) == 501


@pytest.mark.parametrize("body, status", [
    ("", 422), ("Name\nAsha", 422), (b"Email\n\xff\xfe@acme.io", 422), ("a" * (MAX_BYTES + 1), 413),
])
def test_bad_input_gets_a_clear_message(body, status):
    reply = post(body)
    assert reply.status_code == status
    assert reply.json()["error"]


def test_page_and_health():
    assert "contact list" in client.get("/").text
    assert client.get("/health").json() == {"ok": True}
    assert "default-src 'none'" in client.get("/").headers["content-security-policy"]
