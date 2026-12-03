import mysql.connector
import pytest

from hmms import create_app
from config import Config
from hmms.services.maintenance import VALID_TRANSITIONS


@pytest.fixture()
def app():
    return create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret",
        "DB_HOST": Config.DB_HOST,
        "DB_PORT": Config.DB_PORT,
        "DB_USER": Config.DB_USER,
        "DB_PASSWORD": Config.DB_PASSWORD,
        "DB_NAME": Config.DB_NAME,
        "WTF_CSRF_ENABLED": False,
    })


@pytest.fixture()
def client(app):
    return app.test_client()


def test_app_starts(client):
    response = client.get("/login")
    assert response.status_code == 200


def test_role_redirects_to_login(client):
    assert client.get("/student/dashboard").status_code == 302
    assert client.get("/admin/dashboard").status_code == 302
    assert client.get("/staff/dashboard").status_code == 302


def test_role_restriction(client):
    with client.session_transaction() as session:
        session["user_id"] = 1
        session["role"] = "student"
        session["name"] = "Test Student"
        session["csrf_token"] = "test-token"
    response = client.get("/admin/dashboard")
    assert response.status_code == 403


def test_login_page_contains_form(client):
    response = client.get("/login")
    assert b"Email" in response.data
    assert b"Password" in response.data


def test_registration_page(client):
    assert client.get("/register").status_code == 200


def test_valid_status_transitions():
    assert "Approved" in VALID_TRANSITIONS["Pending"]
    assert "Rejected" in VALID_TRANSITIONS["Pending"]
    assert "In Progress" in VALID_TRANSITIONS["Assigned"]
    assert "Completed" in VALID_TRANSITIONS["In Progress"]
    assert VALID_TRANSITIONS["Completed"] == set()


def test_invalid_status_transition():
    assert "Completed" not in VALID_TRANSITIONS["Pending"]


def test_database_connectivity():
    try:
        connection = mysql.connector.connect(
            host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
            password=Config.DB_PASSWORD, database=Config.DB_NAME,
            connection_timeout=4,
        )
    except mysql.connector.Error as error:
        pytest.skip(f"Local XAMPP/MySQL unavailable: {error}")
    assert connection.is_connected()
    connection.close()
