from app import app


def test_app_creates_successfully():
    assert app is not None


def test_home_route_responds():
    client = app.test_client()
    response = client.get("/")
    assert response.status_code in (200, 302)