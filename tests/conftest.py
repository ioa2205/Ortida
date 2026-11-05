import pytest

from ortida.core.demo import seed_demo
from ortida.core.models import AssertionRevision, PublicationClock


@pytest.fixture
def dataset(db, settings):
    settings.STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    # Transactional concurrency tests flush data migrations between cases.
    PublicationClock.objects.get_or_create(pk=1)
    seed_demo()
    return {r.assertion.reference: r for r in AssertionRevision.objects.select_related("assertion", "subject", "object", "author")}
