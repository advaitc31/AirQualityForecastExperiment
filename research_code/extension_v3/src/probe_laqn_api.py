#!/usr/bin/env python3
"""Non-destructive LAQN API connectivity probe.

Uses the documented London Air Quality Network CSV endpoint.  Only a single
site/month is fetched. This script DOES NOT assume ratification, format of
measurement-hour labels, or equivalence to AURN source records.

Run from the project root:
  python extension_v3/src/probe_laqn_api.py

The command writes a raw CSV and machine-readable request manifest under
  extension_v3/data/laqn_api_probe/

Uses Python standard library only. Never touches the original study files.
"""
import csv
import hashlib
import json
import pathlib
import sys
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "laqn_api_probe"
SITE = "KC1"
START = "01-Jan-2023"
END = "01-Feb-2023"
URL = (
    "https://api.erg.ic.ac.uk/AirQuality/Data/Site/Wide/"
    f"SiteCode={SITE}/StartDate={START}/EndDate={END}/csv"
)


def looks_like_tabular_csv(text: str):
    """Return (valid, first rows) while rejecting HTML and JSON error pages."""
    low = text.lstrip().lower()
    if low.startswith(("<", "{", "[")):
        return False, []
    rows = []
    for row in csv.reader(text.splitlines()):
        if row:
            rows.append(row)
        if len(rows) == 4:
            break
    return (len(rows) >= 2 and max(len(r) for r in rows) >= 2), rows


def main():
    print("LAQN API one-month connectivity and format probe")
    print("Site: KC1 (North Kensington); window: 2023-01-01 to 2023-02-01")
    print("Official documented CSV endpoint:")
    print(URL)
    print()
    request = urllib.request.Request(
        URL,
        headers={
            "User-Agent": "Independent-air-quality-research/1.0 (data provenance audit)",
            "Accept": "text/csv,text/plain,*/*",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=75) as response:
            status = getattr(response, "status", None)
            content_type = response.headers.get("Content-Type", "")
            data = response.read(15_000_001)
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        print("DOWNLOAD FAILED:", repr(e))
        print("No original files changed. The LAQN manual CSV route is still available.")
        sys.exit(2)
    if len(data) > 15_000_000:
        print("ERROR: response exceeded 15 MB safety limit for a one-month probe")
        sys.exit(3)
    text = data.decode("utf-8-sig", errors="replace")
    good, preview = looks_like_tabular_csv(text)
    if not good:
        print("ERROR: The endpoint did not return recognizable tabular CSV.")
        print("HTTP status:", status, "Content-Type:", content_type)
        print("Response preview:", repr(text[:350]))
        print("No files were modified.")
        sys.exit(4)
    OUT.mkdir(parents=True, exist_ok=True)
    raw_path = OUT / "KC1_2023_Jan_api_raw.csv"
    if raw_path.exists():
        print("Existing probe file preserved; not overwriting:", raw_path)
        sys.exit(5)
    raw_path.write_bytes(data)
    manifest = {
        "site": SITE,
        "request_start": START,
        "request_end": END,
        "source": "LAQN official AirQuality REST API",
        "request_url": URL,
        "retrieval_type": "raw_documented_sitewide_csv",
        "http_status": status,
        "content_type": content_type,
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "header_preview": preview[:3],
        "note": (
            "Do not assume the API export contains quality flags. Check column "
            "semantics, provisional status, date bounds and time-index convention "
            "before using in modeling. Original observed data only."
        ),
    }
    manifest_path = OUT / "KC1_2023_Jan_api_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print("SUCCESS: received CSV-like response")
    print("HTTP status:", status, "Content-Type:", content_type)
    print("Bytes:", len(data))
    print("CSV header / first lines:")
    for row in preview[:3]:
        print("  ", row[:10])
    print("Saved:", raw_path)
    print("Manifest:", manifest_path)
    print("NEXT: upload both saved files for schema/quality verification.")


if __name__ == "__main__":
    main()
