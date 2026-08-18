import pytest
import requests

from core.cisa_kev import CisaKevSyncError, sync_cisa_kev_entries
from core.models import CisaKevEntry, CisaKevSyncState


class FakeResponse:
    def __init__(self, payload=None, status_code=200, content_type="application/json"):
        self.payload = payload
        self.status_code = status_code
        self.headers = {"Content-Type": content_type}

    def json(self):
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload


def catalog(*entries):
    return {
        "catalogVersion": "2026.07.30",
        "dateReleased": "2026-07-30T12:00:00Z",
        "count": len(entries),
        "vulnerabilities": list(entries),
    }


def kev_entry(cve_id="CVE-2026-0001", product="Product"):
    return {
        "cveID": cve_id,
        "vendorProject": "Vendor",
        "product": product,
        "vulnerabilityName": "Critical bug",
        "dateAdded": "2026-07-29",
        "shortDescription": "A known exploited vulnerability.",
        "requiredAction": "Apply mitigations.",
        "dueDate": "2026-08-20",
        "knownRansomwareCampaignUse": "Known",
        "notes": "https://example.test/advisory",
        "cwes": ["CWE-79"],
    }


@pytest.mark.django_db
def test_sync_creates_entries():
    result = sync_cisa_kev_entries(lambda *_, **__: FakeResponse(catalog(kev_entry())))

    entry = CisaKevEntry.objects.get(cve_id="CVE-2026-0001")
    assert result.created == 1
    assert result.updated == 0
    assert entry.product == "Product"
    assert entry.cwes == ["CWE-79"]
    assert entry.first_seen_at is not None
    assert entry.last_seen_at is not None


@pytest.mark.django_db
def test_sync_updates_changed_entry_without_duplicate():
    sync_cisa_kev_entries(lambda *_, **__: FakeResponse(catalog(kev_entry())))
    first_seen = CisaKevEntry.objects.get(cve_id="CVE-2026-0001").first_seen_at

    result = sync_cisa_kev_entries(
        lambda *_, **__: FakeResponse(catalog(kev_entry(product="New Product")))
    )

    entry = CisaKevEntry.objects.get(cve_id="CVE-2026-0001")
    assert result.created == 0
    assert result.updated == 1
    assert CisaKevEntry.objects.count() == 1
    assert entry.product == "New Product"
    assert entry.first_seen_at == first_seen


@pytest.mark.django_db
def test_sync_counts_unchanged_entries():
    sync_cisa_kev_entries(lambda *_, **__: FakeResponse(catalog(kev_entry())))

    result = sync_cisa_kev_entries(lambda *_, **__: FakeResponse(catalog(kev_entry())))

    assert result.created == 0
    assert result.updated == 0
    assert result.unchanged == 1


@pytest.mark.django_db
def test_sync_failure_does_not_delete_existing_entries():
    sync_cisa_kev_entries(lambda *_, **__: FakeResponse(catalog(kev_entry())))

    def raise_timeout(*_, **__):
        raise requests.Timeout("timeout")

    with pytest.raises(CisaKevSyncError):
        sync_cisa_kev_entries(raise_timeout)

    assert CisaKevEntry.objects.filter(cve_id="CVE-2026-0001").exists()
    assert CisaKevSyncState.objects.filter(error_count=1).exists()


@pytest.mark.django_db
def test_sync_rejects_invalid_catalog_structure():
    with pytest.raises(CisaKevSyncError):
        sync_cisa_kev_entries(lambda *_, **__: FakeResponse({"bad": []}))

    assert CisaKevEntry.objects.count() == 0
    assert CisaKevSyncState.objects.filter(error_count=1).exists()
