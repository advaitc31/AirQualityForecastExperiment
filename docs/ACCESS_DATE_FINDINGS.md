# Historical access date findings

LAQN: monthly raw-download manifests record retrieved_at_utc and hashes. All 168 available monthly manifests were checked against their raw CSVs. The full timestamps and source filenames are in provenance/data_access_dates.csv. KC1 2021–2024 was retrieved on 2026-10-27 UTC; KC1 2025 on 2026-10-29 UTC. The other audited monthly records concern the original site-screening and MY1 2025, not extra rows in the requested table.

AURN MY1 and NOAA Heathrow: the manifest records 2026-10-17 22:19:19 UTC. However, test.R unconditionally writes the timestamp after either fresh retrieval or cached-file reuse. This is a genuine preserved manifest value but not verified evidence of the initial download. Cite it only with that qualification or leave the initial access date unverified.

AURN geographic: all 40 annual source files have matching URL/hash evidence; no actual access timestamp was stored. Open-Meteo geographic: all four responses have matching URL/hash evidence; no actual access timestamp was stored. Do not replace missing access dates with filesystem times, the pre-fit lock date or observation years.

London Copernicus: conversion audits identify source data and clocks, but an initial service access date was not verified. No historical access date has been assigned from the current web lookup.
