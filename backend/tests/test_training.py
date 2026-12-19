import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient
from apps.training.models import GuardianLinkEvent, Learner


@pytest.mark.django_db
def test_learner_and_course_management_and_permissions():
    users = get_user_model().objects
    office = users.create_user(username="office", email="office@example.com", password="test", role="office")
    learner = users.create_user(username="learner", email="learner@example.com", password="test", role="learner")
    other = users.create_user(username="other", email="other@example.com", password="test", role="learner")
    client = APIClient()
    assert client.get("/api/courses/").status_code == 401
    client.force_authenticate(office)
    assert client.post("/api/learners/", {"user": str(office.pk)}, format="json").status_code == 400
    profile = client.post("/api/learners/", {"user": str(learner.pk)}, format="json")
    assert profile.status_code == 201
    assert client.post("/api/learners/", {"user": str(learner.pk)}, format="json").status_code == 400
    assert client.patch(f"/api/learners/{profile.data['id']}/", {"user": str(other.pk)}, format="json").status_code == 400
    course = client.post("/api/courses/", {"name": "Driving basics"}, format="json")
    assert course.status_code == 201
    course_url = f"/api/courses/{course.data['id']}/"
    assert client.patch(course_url, {"is_active": False}, format="json").status_code == 200
    assert client.delete(course_url).status_code == 405
    client.force_authenticate(learner)
    assert client.get("/api/learners/").status_code == 403
    assert client.get(course_url).status_code == 403


@pytest.mark.django_db
def test_enrollment_snapshots_course_and_rejects_inactive_course():
    users = get_user_model().objects
    office = users.create_user(username="office", email="office@example.com", password="test", role="office")
    learner = users.create_user(username="learner", email="learner@example.com", password="test", role="learner")
    client = APIClient()
    client.force_authenticate(office)
    profile = client.post("/api/learners/", {"user": str(learner.pk)}, format="json").data
    course = client.post("/api/courses/", {"name": "Original", "description": "Original description"}, format="json").data
    enrollment = client.post("/api/enrollments/", {"learner": profile["id"], "course": course["id"], "course_name": "Forged"}, format="json")
    assert enrollment.status_code == 201
    assert enrollment.data["course_name"] == "Original"
    assert str(enrollment.data["created_by"]) == str(office.pk)
    client.patch(f"/api/courses/{course['id']}/", {"name": "Changed", "description": "Changed", "is_active": False}, format="json")
    url = f"/api/enrollments/{enrollment.data['id']}/"
    saved = client.get(url)
    assert saved.data["course_name"] == "Original"
    assert saved.data["course_description"] == "Original description"
    assert client.post("/api/enrollments/", {"learner": profile["id"], "course": course["id"]}, format="json").status_code == 400
    assert client.patch(url, {"course_name": "Altered"}, format="json").status_code == 405
    assert client.delete(url).status_code == 405
    client.force_authenticate(learner)
    assert client.get(url).status_code == 403


@pytest.mark.django_db
def test_guardian_access_is_scoped_and_revocable():
    users = get_user_model().objects
    office = users.create_user(username="office", email="office@example.com", password="test", role="office")
    parent = users.create_user(username="parent", email="parent@example.com", password="test", role="parent")
    learner = users.create_user(username="learner", email="learner@example.com", password="test", role="learner")
    other = users.create_user(username="other", email="other@example.com", password="test", role="learner")
    profile = Learner.objects.create(user=learner)
    other_profile = Learner.objects.create(user=other)
    client = APIClient()
    client.force_authenticate(office)
    assert client.post("/api/guardian-links/", {"guardian": str(learner.pk), "learner": str(profile.pk)}, format="json").status_code == 400
    data = {"guardian": str(parent.pk), "learner": str(profile.pk)}
    link = client.post("/api/guardian-links/", data, format="json")
    assert link.status_code == 201
    assert client.post("/api/guardian-links/", data, format="json").status_code == 400
    client.force_authenticate(parent)
    assert client.get("/api/my-learners/").data["count"] == 1
    assert client.get(f"/api/my-learners/{profile.pk}/").status_code == 200
    assert client.get(f"/api/my-learners/{other_profile.pk}/").status_code == 404
    assert client.get("/api/guardian-links/").status_code == 403
    client.force_authenticate(learner)
    assert client.get(f"/api/my-learners/{profile.pk}/").status_code == 200
    assert client.get(f"/api/my-learners/{other_profile.pk}/").status_code == 404
    client.force_authenticate(office)
    assert client.delete(f"/api/guardian-links/{link.data['id']}/").status_code == 204
    assert list(GuardianLinkEvent.objects.order_by("id").values_list("action", flat=True)) == ["granted", "revoked"]
    client.force_authenticate(parent)
    assert client.get(f"/api/my-learners/{profile.pk}/").status_code == 404
