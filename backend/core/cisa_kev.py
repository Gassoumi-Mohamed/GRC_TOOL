from dataclasses import dataclass
from datetime import datetime
from typing import Any

import requests
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from core.models import CisaKevEntry, CisaKevSyncState


CISA_KEV_FEED_URL = (
    "https://www.cisa.gov/sites/default/files/feeds/"
    "known_exploited_vulnerabilities.json"
)
SYNC_TIMEOUT_SECONDS = 20


class CisaKevSyncError(Exception):
    pass


@dataclass
class CisaKevSyncResult:
    catalog_version: str
    date_released: datetime | None
    total_received: int
    created: int
    updated: int
    unchanged: int
    errors: int = 0
    error_message: str = ""

    def to_dict(self):
        return {
            "catalog_version": self.catalog_version,
            "date_released": self.date_released,
            "total_received": self.total_received,
            "created": self.created,
            "updated": self.updated,
            "unchanged": self.unchanged,
            "errors": self.errors,
            "error_message": self.error_message,
        }


def _parse_catalog_datetime(value: Any):
    if not value:
        return None
    if isinstance(value, datetime):
        return value if timezone.is_aware(value) else timezone.make_aware(value)
    parsed_dt = parse_datetime(str(value))
    if parsed_dt:
        return parsed_dt if timezone.is_aware(parsed_dt) else timezone.make_aware(parsed_dt)
    parsed_date = parse_date(str(value))
    if parsed_date:
        return timezone.make_aware(datetime.combine(parsed_date, datetime.min.time()))
    return None


def _parse_catalog_date(value: Any):
    if not value:
        return None
    if isinstance(value, datetime):
        return value.date()
    return parse_date(str(value))


def _normalize_cwes(value: Any) -> list[str]:
    if value in (None, ""):
        return []
    if isinstance(value, list):
        return [str(item).strip() for item in value if str(item).strip()]
    return [part.strip() for part in str(value).replace(",", ";").split(";") if part.strip()]


def _normalize_entry(raw: dict[str, Any], now) -> dict[str, Any]:
    cve_id = str(raw.get("cveID", "")).strip().upper()
    if not cve_id:
        raise CisaKevSyncError("CISA KEV entry without cveID")

    return {
        "cve_id": cve_id,
        "vendor_project": str(raw.get("vendorProject", "")).strip(),
        "product": str(raw.get("product", "")).strip(),
        "vulnerability_name": str(raw.get("vulnerabilityName", "")).strip(),
        "short_description": str(raw.get("shortDescription", "")).strip(),
        "required_action": str(raw.get("requiredAction", "")).strip(),
        "date_added": _parse_catalog_date(raw.get("dateAdded")),
        "due_date": _parse_catalog_date(raw.get("dueDate")),
        "known_ransomware_campaign_use": str(
            raw.get("knownRansomwareCampaignUse", "")
        ).strip(),
        "notes": str(raw.get("notes", "")).strip(),
        "cwes": _normalize_cwes(raw.get("cwes")),
        "source_url": CISA_KEV_FEED_URL,
        "last_seen_at": now,
    }


def _fetch_catalog(http_get=requests.get) -> dict[str, Any]:
    try:
        response = http_get(CISA_KEV_FEED_URL, timeout=SYNC_TIMEOUT_SECONDS)
    except requests.RequestException as exc:
        raise CisaKevSyncError(f"CISA KEV catalog unavailable: {exc}") from exc

    if response.status_code != 200:
        raise CisaKevSyncError(f"CISA KEV catalog returned HTTP {response.status_code}")

    content_type = response.headers.get("Content-Type", "").lower()
    if "json" not in content_type:
        raise CisaKevSyncError("CISA KEV catalog did not return JSON")

    try:
        data = response.json()
    except ValueError as exc:
        raise CisaKevSyncError("CISA KEV catalog contains invalid JSON") from exc

    if not isinstance(data, dict) or not isinstance(data.get("vulnerabilities"), list):
        raise CisaKevSyncError("CISA KEV catalog has an invalid structure")

    return data


def _record_sync_state(result: CisaKevSyncResult):
    return CisaKevSyncState.objects.create(
        synced_at=timezone.now(),
        catalog_version=result.catalog_version,
        date_released=result.date_released,
        total_received=result.total_received,
        created_count=result.created,
        updated_count=result.updated,
        unchanged_count=result.unchanged,
        error_count=result.errors,
        error_message=result.error_message,
    )


def sync_cisa_kev_entries(http_get=requests.get) -> CisaKevSyncResult:
    try:
        data = _fetch_catalog(http_get=http_get)
        now = timezone.now()
        raw_entries = data["vulnerabilities"]
        normalized_entries = [_normalize_entry(entry, now) for entry in raw_entries]
        catalog_version = str(data.get("catalogVersion", "")).strip()
        date_released = _parse_catalog_datetime(data.get("dateReleased"))

        cve_ids = [entry["cve_id"] for entry in normalized_entries]
        existing = {
            entry.cve_id: entry
            for entry in CisaKevEntry.objects.filter(cve_id__in=cve_ids)
        }

        create_entries = []
        update_entries = []
        unchanged_entries = []
        mutable_fields = [
            "vendor_project",
            "product",
            "vulnerability_name",
            "short_description",
            "required_action",
            "date_added",
            "due_date",
            "known_ransomware_campaign_use",
            "notes",
            "cwes",
            "source_url",
        ]

        for entry_data in normalized_entries:
            existing_entry = existing.get(entry_data["cve_id"])
            if existing_entry is None:
                create_entries.append(CisaKevEntry(first_seen_at=now, **entry_data))
                continue

            changed = False
            for field in mutable_fields:
                if getattr(existing_entry, field) != entry_data[field]:
                    setattr(existing_entry, field, entry_data[field])
                    changed = True
            existing_entry.last_seen_at = now
            existing_entry.updated_at = now
            if changed:
                update_entries.append(existing_entry)
            else:
                unchanged_entries.append(existing_entry)

        result = CisaKevSyncResult(
            catalog_version=catalog_version,
            date_released=date_released,
            total_received=len(normalized_entries),
            created=len(create_entries),
            updated=len(update_entries),
            unchanged=len(unchanged_entries),
        )

        with transaction.atomic():
            if create_entries:
                CisaKevEntry.objects.bulk_create(create_entries)
            if update_entries:
                CisaKevEntry.objects.bulk_update(
                    update_entries, [*mutable_fields, "last_seen_at", "updated_at"]
                )
            if unchanged_entries:
                CisaKevEntry.objects.bulk_update(
                    unchanged_entries, ["last_seen_at", "updated_at"]
                )
            _record_sync_state(result)

        return result
    except CisaKevSyncError as exc:
        result = CisaKevSyncResult(
            catalog_version="",
            date_released=None,
            total_received=0,
            created=0,
            updated=0,
            unchanged=0,
            errors=1,
            error_message=str(exc),
        )
        _record_sync_state(result)
        raise
