from datetime import datetime, timezone

import pytest
from django.urls import reverse

from apps.core.management.commands.check_stale_places import classify_place, match_place
from apps.core.models import CommunitySubmission
from apps.directory.models import Business

NOW = datetime(2026, 12, 13, tzinfo=timezone.utc)


def test_classify_closed_stale_ok_notfound():
    assert classify_place({"businessStatus": "CLOSED_PERMANENTLY"}, NOW)[0] == "closed"
    old = {"reviews": [{"publishTime": "2023-01-01T00:00:00Z"}]}
    assert classify_place(old, NOW)[0] == "stale"
    new = {"reviews": [{"publishTime": "2026-10-01T00:00:00Z"}]}
    assert classify_place(new, NOW)[0] == "ok"
    assert classify_place(None, NOW)[0] == "not_found"


def test_match_place_by_name_and_distance():
    pl = [{"displayName": {"text": "Rincón de los Sabores"}, "location": {"latitude": -34.6, "longitude": -58.6}}]
    assert match_place("El Rincon de los Sabores Fiambreria", -34.6, -58.6, pl)
    assert match_place("El Rincon de los Sabores Fiambreria", -34.7, -58.6, pl) is None


@pytest.mark.django_db
def test_three_distinct_reports_hide_business(client):
    biz = Business.objects.create(name="Local Fantasma", address="Calle 1", is_active=True)
    url = reverse("core:submit")
    for i in range(3):
        client.post(url, {
            "submission_type": "correccion", "title": biz.name, "business_slug": biz.slug,
            "applicant_name": f"V{i}", "applicant_contact": f"vecino{i}@mail.com", "description": "Cerró",
        })
        biz.refresh_from_db()
        assert biz.is_active is (i < 2)
    assert biz.locked_from_staging is True
    assert CommunitySubmission.objects.filter(business_slug=biz.slug).count() == 3


@pytest.mark.django_db
def test_repeated_reports_from_same_contact_do_not_hide(client):
    biz = Business.objects.create(name="Local Real", address="Calle 2", is_active=True)
    for _ in range(4):
        client.post(reverse("core:submit"), {
            "submission_type": "correccion", "title": biz.name, "business_slug": biz.slug,
            "applicant_name": "Spam", "applicant_contact": "spam@mail.com", "description": "Cerró",
        })
    biz.refresh_from_db()
    assert biz.is_active is True
