# Design guidance

Status: No user interface or approved visual direction found
Last reviewed: 2026-11-28; source revision `2f909fa959b821f8ba8029732271b9b3f77a9aac`

## Source observations

The repository contains an HTTP API and no frontend, templates, or visual assets. Its observable interface is the HTTP contract in [docs/API.md](docs/API.md), not a graphical user interface. No visual system or interaction design has been approved or implemented in this repository.

## Direction and open decisions

Do not infer UI requirements from the API. If a UI is added, confirm intended users, accessibility needs, supported devices, and visual references with the product owner before defining a design system. Keep API behavior in `docs/API.md` and accepted visual rules here.
