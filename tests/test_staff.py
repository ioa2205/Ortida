from time import time

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from django.utils import timezone
from django_otp.oath import TOTP
from django_otp.plugins.otp_totp.models import TOTPDevice

from ortida.core.models import Assertion, AssertionRevision, AuditEvent, Citation, EditorialMembership

PASSWORD = "synthetic staff test password"
LOGIN = "/en/staff/sign-in"


@pytest.fixture
def local_staff(dataset, settings):
    settings.DEBUG = True
    settings.ON_RAILWAY = False
    return dataset["REL-DEMO-001"]


def device_for(user):
    user.set_password(PASSWORD)
    user.save(update_fields=["password"])
    return TOTPDevice.objects.create(user=user, name="Synthetic test device", confirmed=True)


def login_fields(device):
    totp = TOTP(device.bin_key, device.step, device.t0, device.digits, device.drift)
    totp.time = time()
    return {"username": device.user.username, "password": PASSWORD, "otp_token": f"{totp.token():06d}"}


def post_with_csrf(client, path, data=None):
    return client.post(path, {**(data or {}), "csrfmiddlewaretoken": client.cookies["csrftoken"].value})


def sign_in(client, device):
    assert client.get(LOGIN).status_code == 200
    return post_with_csrf(client, LOGIN, login_fields(device))


def new_draft(original, author, *, reference="REL-STAFF-1", scope="Private fixture draft"):
    assertion = Assertion.objects.create(reference=reference)
    draft = AssertionRevision.objects.create(
        assertion=assertion, number=1, subject=original.subject, object=original.object, predicate=original.predicate,
        scope=scope, temporal=original.temporal, details=original.details, author=author,
    )
    for citation in original.citations.all():
        Citation.objects.create(revision=draft, source=citation.source, stance=citation.stance,
                                fields=citation.fields, locator=citation.locator, excerpt=citation.excerpt,
                                public_excerpt=citation.public_excerpt)
    return draft


def test_staff_sign_in_requires_csrf_and_fresh_totp_and_rotates_session(local_staff):
    device = device_for(local_staff.author)
    client = Client(enforce_csrf_checks=True)
    session = client.session
    session["fixture"] = True
    session.save()
    old_key = session.session_key
    client.get(LOGIN)
    fields = login_fields(device)
    assert client.post(LOGIN, fields).status_code == 403
    assert post_with_csrf(client, LOGIN, {**fields, "otp_token": ""}).status_code == 200
    assert client.get("/en/staff").status_code == 302
    result = post_with_csrf(client, LOGIN, {**fields, "next": "https://example.org"})
    assert result.url == "/en/staff"
    assert client.session.session_key != old_key
    assert 3500 <= (client.session.get_expiry_date() - timezone.now()).total_seconds() <= 3600
    assert client.get("/en/staff").status_code == 200

    other = Client(enforce_csrf_checks=True)
    other.get(LOGIN)
    assert post_with_csrf(other, LOGIN, fields).status_code == 200
    assert other.get("/en/staff").status_code == 302
    assert AuditEvent.objects.filter(action="staff_sign_in", actor=device.user).count() == 1
    assert client.get("/en/staff/sign-out").status_code == 405
    assert post_with_csrf(client, "/en/staff/sign-out").url == LOGIN
    assert client.get("/en/staff").status_code == 302


def test_author_and_reviewer_can_access_only_eligible_drafts(local_staff):
    author = local_staff.author
    reviewer = get_user_model().objects.get(username="SYNTHETIC_REVIEWER")
    draft = new_draft(local_staff, author)
    other = new_draft(local_staff, reviewer, reference="REL-STAFF-2", scope="Separate private fixture")
    url = f"/en/staff/drafts/{draft.pk}"
    author_client = Client(enforce_csrf_checks=True)
    review_client = Client(enforce_csrf_checks=True)
    assert author_client.get(url).status_code == 404
    author_client.force_login(author)
    assert author_client.get(url).status_code == 404
    assert sign_in(author_client, device_for(author)).url == "/en/staff"
    assert sign_in(review_client, device_for(reviewer)).url == "/en/staff"
    assert review_client.get(url).status_code == 404
    assert author_client.get(f"/en/staff/drafts/{other.pk}").status_code == 404
    assert b"Separate private fixture" not in author_client.get("/en/staff").content
    assert author_client.get(url)["Cache-Control"] == "no-store"
    assert author_client.post(url + "/submit").status_code == 403
    assert post_with_csrf(author_client, url + "/submit").url == url
    draft.refresh_from_db()
    assert draft.submitted_at and draft.published_at is None
    assert review_client.get(url).status_code == 200
    assert post_with_csrf(review_client, url + "/submit").status_code == 404
    assert author_client.get(f"/en/records/{draft.assertion_id}").status_code == 404
    assert AuditEvent.objects.filter(action="staff_submit_draft", actor=author, target=str(draft.pk)).count() == 1


@pytest.mark.parametrize("revoked", ["role", "device"])
def test_staff_access_checks_current_role_and_device(local_staff, revoked):
    user = local_staff.author
    device = device_for(user)
    client = Client(enforce_csrf_checks=True)
    draft = new_draft(local_staff, user)
    url = f"/en/staff/drafts/{draft.pk}"
    assert sign_in(client, device).status_code == 302
    assert client.get(url).status_code == 200
    if revoked == "role":
        EditorialMembership.objects.filter(user=user).update(can_prepare=False)
    else:
        TOTPDevice.objects.filter(pk=device.pk).update(confirmed=False)
    assert client.get(url).status_code == 404
    assert AuditEvent.objects.filter(action="staff_read_draft", actor=user).count() == 1


def test_staff_routes_are_local_and_technical_admin_needs_explicit_role(local_staff, settings):
    admin = get_user_model().objects.create_superuser(username="SYNTHETIC_ADMIN", password=None)
    client = Client(enforce_csrf_checks=True)
    assert sign_in(client, device_for(admin)).status_code == 200
    assert client.get("/en/staff").status_code == 302
    assert client.get(LOGIN, REMOTE_ADDR="192.0.2.1").status_code == 404
    settings.ON_RAILWAY = True
    assert client.get(LOGIN).status_code == 404
