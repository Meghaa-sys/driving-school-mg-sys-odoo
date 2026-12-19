import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from apps.enquiries.models import Enquiry, EnquiryStatusChange
from apps.training.models import Learner


@pytest.fixture
def office(db):
    return get_user_model().objects.create_user(username="office", email="office@example.com", password="test-pass", role="office")


@pytest.mark.django_db
def test_office_can_manage_enquiry_with_status_history(office):
    client = APIClient()
    client.force_authenticate(office)
    created = client.post("/api/enquiries/", {"name": "Alex", "phone": "123456789"}, format="json")
    assert created.status_code == 201
    url = f"/api/enquiries/{created.data['id']}/"
    assert client.patch(url, {"status": "contacted"}, format="json").status_code == 200
    assert client.patch(url, {"notes": "Called"}, format="json").status_code == 200
    history = client.get(url + "history/")
    assert history.status_code == 200
    assert [(x["previous_status"], x["new_status"]) for x in history.data["results"]] == [("", "new"), ("new", "contacted")]
    assert client.delete(url).status_code == 405
    assert client.get("/api/enquiries/").data["count"] == 1


@pytest.mark.django_db
def test_enquiry_permissions_and_validation(office):
    enquiry = Enquiry.objects.create(name="Alex", phone="123")
    client = APIClient()
    assert client.get("/api/enquiries/").status_code == 401
    learner = get_user_model().objects.create_user(username="learner", email="learner@example.com", password="test-pass", role="learner")
    client.force_authenticate(learner)
    assert client.get("/api/enquiries/").status_code == 403
    assert client.get(f"/api/enquiries/{enquiry.pk}/history/").status_code == 403
    client.force_authenticate(office)
    assert client.post("/api/enquiries/", {"name": "Missing contact"}, format="json").status_code == 400
    assert client.patch(f"/api/enquiries/{enquiry.pk}/", {"status": "invalid"}, format="json").status_code == 400
    assert EnquiryStatusChange.objects.count() == 0


@pytest.mark.django_db
def test_conversion_links_one_learner_and_records_status_change(office):
    users = get_user_model().objects
    learner = Learner.objects.create(user=users.create_user(username="alex", email="alex@example.com", role="learner"))
    other = Learner.objects.create(user=users.create_user(username="other", email="other@example.com", role="learner"))
    enquiry = Enquiry.objects.create(name="Alex", phone="123", status="contacted")
    url = f"/api/enquiries/{enquiry.pk}/"
    client = APIClient()
    client.force_authenticate(learner.user)
    assert client.post(url + "conversion/", {"learner": str(learner.pk)}, format="json").status_code == 403
    client.force_authenticate(office)
    assert client.patch(url, {"status": "converted"}, format="json").status_code == 400
    converted = client.post(url + "conversion/", {"learner": str(learner.pk)}, format="json")
    assert converted.status_code == 201
    assert client.post(url + "conversion/", {"learner": str(learner.pk)}, format="json").status_code == 200
    assert client.post(url + "conversion/", {"learner": str(other.pk)}, format="json").status_code == 400
    assert client.get(url + "conversion/").json()["learner"] == str(learner.pk)
    assert client.get(url).data["status"] == "converted"
    assert client.patch(url, {"status": "closed"}, format="json").status_code == 400
    history = client.get(url + "history/").data["results"]
    assert [(event["previous_status"], event["new_status"]) for event in history] == [("contacted", "converted")]
