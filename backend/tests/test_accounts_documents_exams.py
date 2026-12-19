from uuid import uuid4

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APIClient

from apps.accounts.models import AccountAuditEvent, User
from apps.training.models import Learner


def make_user(role):
    username = uuid4().hex
    return User.objects.create_user(username=username, email=f"{username}@example.com", role=role)


@pytest.mark.django_db
def test_account_deactivation_disables_old_sessions_after_reactivation():
    admin = make_user(User.Role.ADMIN)
    office = make_user(User.Role.OFFICE)
    client = APIClient()
    client.force_authenticate(office)
    data = {
        "username": "new-learner", "email": "learner@example.com", "role": "learner",
        "password": "snowshoe-fir-entrance-95",
    }
    assert client.post("/api/accounts/", data, format="json").status_code == 403
    client.force_authenticate(admin)
    assert client.post("/api/accounts/", dict(data, role="admin"), format="json").status_code == 400
    created = client.post("/api/accounts/", data, format="json")
    assert created.status_code == 201
    assert "password" not in created.data
    url = f"/api/accounts/{created.data['id']}/"
    user_client = APIClient()
    tokens = user_client.post(
        "/api/auth/login/", {"username": data["username"], "password": data["password"]}, format="json",
    ).data
    assert client.post(url + "deactivate/").status_code == 200
    assert client.post(url + "activate/").status_code == 400
    reset = {"password": "storm-anchor-raindrop-634"}
    assert client.post(url + "reset-password/", reset, format="json").status_code == 200
    assert client.post(url + "activate/").status_code == 200
    user_client.credentials(HTTP_AUTHORIZATION="Bearer " + tokens["access"])
    assert user_client.get("/api/auth/me/").status_code == 401
    assert user_client.post("/api/auth/refresh/", {"refresh": tokens["refresh"]}, format="json").status_code == 401
    assert user_client.post("/api/auth/login/", {"username": data["username"], **reset}, format="json").status_code == 200
    assert AccountAuditEvent.objects.filter(actor=admin, user_id=created.data["id"]).count() == 4


@pytest.mark.django_db
def test_private_documents_are_downloaded_only_by_owner_and_staff():
    learner = Learner.objects.create(user=make_user(User.Role.LEARNER))
    other = Learner.objects.create(user=make_user(User.Role.LEARNER))
    instructor = make_user(User.Role.INSTRUCTOR)
    staff = make_user(User.Role.OFFICE)
    client = APIClient()
    endpoint = "/api/learner-documents/"

    def upload(learner_id):
        return client.post(endpoint, {
            "learner": str(learner_id), "label": "Proof of identity",
            "file": SimpleUploadedFile("proof.pdf", b"%PDF-1.7\nexample"),
        })

    client.force_authenticate(learner.user)
    assert upload(other.pk).status_code == 400
    result = upload(learner.pk)
    assert result.status_code == 201
    assert "content" not in result.data and "file" not in result.data
    url = f"{endpoint}{result.data['id']}/download/"
    client.force_authenticate(other.user)
    assert client.get(url).status_code == 404
    assert client.get(endpoint).data["count"] == 0
    client.force_authenticate(instructor)
    assert client.get(url).status_code == 403
    client.force_authenticate(staff)
    download = client.get(url)
    assert download.status_code == 200
    assert b"".join(download.streaming_content) == b"%PDF-1.7\nexample"
    assert download["Cache-Control"] == "private, no-store"
    assert download["Content-Disposition"] == 'attachment; filename="proof.pdf"'


@pytest.mark.django_db
def test_exam_grades_once_without_returning_the_answer_key():
    staff = make_user(User.Role.OFFICE)
    learner = Learner.objects.create(user=make_user(User.Role.LEARNER))
    other = Learner.objects.create(user=make_user(User.Role.LEARNER))
    client = APIClient()
    client.force_authenticate(staff)
    authored = {
        "title": "Practice test", "pass_percentage": 60,
        "questions": [
            {"prompt": "Choose A", "choices": ["A", "B"], "answer_index": 0},
            {"prompt": "Choose C", "choices": ["D", "C"], "answer_index": 1},
        ],
    }
    exam = client.post("/api/practice-exams/", authored, format="json")
    assert exam.status_code == 201
    url = f"/api/practice-exams/{exam.data['id']}/"
    assert "answer_index" not in exam.data["questions"][0]
    client.force_authenticate(learner.user)
    assert "answer_index" not in client.get(url).data["questions"][0]
    assert client.post(url + "submit/", {"answers": [0, 2]}, format="json").status_code == 400
    attempt = client.post(url + "submit/", {"answers": [0, 1]}, format="json")
    assert attempt.status_code == 201
    assert attempt.data["passed"] and attempt.data["correct_count"] == 2
    assert client.post(url + "submit/", {"answers": [0, 1]}, format="json").status_code == 200
    assert client.post(url + "submit/", {"answers": [1, 1]}, format="json").status_code == 409
    assert "answers" not in client.get(url + "result/").data
    client.force_authenticate(other.user)
    assert client.get(url + "result/").status_code == 404
