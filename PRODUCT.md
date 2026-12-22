# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack
delegated: Python (FastAPI) backend with one collector per source and SQLite history; static HTML/CSS/JS frontend with MapLibre GL, no build step. Chosen because the owner works in PyCharm on Windows and it must start with one command.

## Users
The owner, a Bucharest student in electronics and business, who shows it as a portfolio piece. Secondary: whoever he shows it to (recruiters, colleagues), opening it once with no explanation.

## Product Purpose
Show Bucharest as one living thing: every public vehicle, slow street, reported hazard, heating failure, air sensor and local story on a single map. Success: in five seconds a stranger sees the whole city moving and understands it is real.

## Positioning
It joins municipal sources that are otherwise only visible on separate sites (TPBI, Termoenergetica, sensor.community, local press).

## Operating Context
Runs locally on Windows, opened in a desktop browser; also shown on a phone.

## Capabilities and Constraints
- Interface in Romanian.
- Sources verified 2026-12-22: maps.mo-bi.ro /api/busData, /api/trafficdata, /api/alertdata; cmteb.ro status table and map; data.sensor.community; b365.ro and buletin.de RSS.
- mo-bi.ro endpoints are undocumented and terms of reuse are not confirmed; poll gently, attribute, and ask TPBI before any public launch.
- Vehicle licence plates are present in the source and must be dropped.
- A source that fails must be shown as failed, never as an empty city. Data age is always visible.
- News location is inferred from text and must be labelled approximate.

## Evidence on Hand
Live feeds only. No user numbers, testimonials or partners exist; do not invent any.

## Product Principles
- The city leads; the interface recedes.
- Every colour means something.
- Never fake liveness: show age, show failure.
- Any mark can be opened and traced to its source.
