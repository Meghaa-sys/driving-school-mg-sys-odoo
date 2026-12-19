import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient
from apps.accounts.models import AccountAuditEvent


@pytest.fixture
def client():
    cache.clear()
    return APIClient()


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user(
        username="learner", email="learner@example.com", password="a-strong-test-password", role="learner"
    )


def login(client):
    return client.post("/api/auth/login/", {"username": "learner", "password": "a-strong-test-password"}, format="json")


@pytest.mark.django_db
def test_login_me_refresh_and_logout(client, user):
    response = login(client)
    assert response.status_code == 200
    original = response.data["refresh"]
    client.credentials(HTTP_AUTHORIZATION="Bearer " + response.data["access"])
    me = client.get("/api/auth/me/")
    assert me.status_code == 200
    assert me.data["role"] == "learner"
    assert "password" not in me.data
    rotated = client.post("/api/auth/refresh/", {"refresh": original}, format="json")
    assert rotated.status_code == 200
    assert client.post("/api/auth/refresh/", {"refresh": original}, format="json").status_code == 401
    new_refresh = rotated.data["refresh"]
    assert client.post("/api/auth/logout/", {"refresh": new_refresh}, format="json").status_code == 204
    assert client.post("/api/auth/refresh/", {"refresh": new_refresh}, format="json").status_code == 401


@pytest.mark.django_db
def test_authentication_denies_inactive_and_wrong_password(client, user):
    assert client.get("/api/auth/me/").status_code == 401
    assert client.post("/api/auth/login/", {"username": "learner", "password": "wrong"}, format="json").status_code == 401
    tokens = login(client).data
    user.is_active = False
    user.save()
    client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens["access"])
    assert client.get("/api/auth/me/").status_code == 401
    assert login(client).status_code == 401
    assert client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code == 401


@pytest.mark.django_db
def test_logout_cannot_revoke_another_users_token(client, user):
    other = get_user_model().objects.create_user(username="other", email="other@example.com", password="another-strong-password", role="office")
    own = login(client).data
    other_tokens = client.post("/api/auth/login/", {"username": other.username, "password": "another-strong-password"}, format="json").data
    client.credentials(HTTP_AUTHORIZATION="Bearer " + own["access"])
    assert client.post("/api/auth/logout/", {"refresh": other_tokens["refresh"]}, format="json").status_code == 400
    assert client.post("/api/auth/refresh/", {"refresh": other_tokens["refresh"]}, format="json").status_code == 200


@pytest.mark.django_db
def test_login_is_throttled(client, user):
    for _ in range(10):
        assert client.post("/api/auth/login/", {"username": "learner", "password": "wrong"}, format="json").status_code == 401
    assert client.post("/api/auth/login/", {"username": "learner", "password": "wrong"}, format="json").status_code == 429


@pytest.mark.django_db
def test_password_change_revokes_all_existing_tokens_and_records_event(client, user):
    first = login(client).data
    second = login(client).data
    client.credentials(HTTP_AUTHORIZATION="Bearer " + first["access"])
    result = client.post("/api/auth/password/", {"current_password": "a-strong-test-password", "new_password": "completely-new-secure-passphrase"}, format="json")
    assert result.status_code == 204
    assert AccountAuditEvent.objects.filter(user=user, action="password_changed").count() == 1
    for tokens in (first, second):
        client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens["access"])
        assert client.get("/api/auth/me/").status_code == 401
        assert client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code == 401
    client.credentials()
    assert login(client).status_code == 401
    assert client.post("/api/auth/login/", {"username": "learner", "password": "completely-new-secure-passphrase"}, format="json").status_code == 200


@pytest.mark.django_db
def test_password_change_rejects_bad_current_or_weak_new_password(client, user):
    client.credentials(HTTP_AUTHORIZATION="Bearer " + login(client).data["access"])
    for current, new in (("wrong", "another-good-passphrase"), ("a-strong-test-password", "123")):
        assert client.post("/api/auth/password/", {"current_password": current, "new_password": new}, format="json").status_code == 400
    assert not AccountAuditEvent.objects.exists()
    assert client.get("/api/auth/me/").status_code == 200
