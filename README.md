# Digital Inspection & Quality Control

Production-style inspection and traceability app for industrial quality workflows.

## Overview

This project turns a paper or spreadsheet-based inspection process into a structured digital workflow. It captures inspection results, validates required fields, records defect categories, preserves traceability by component, and visualizes quality KPIs for engineering and operations teams.

## Business Problem

In many factories, inspection data is fragmented across forms, email threads, and shared files. That makes it hard to answer simple but important questions:

- Which components failed repeatedly?
- Which defect types are increasing?
- Who released the part and when?
- What is the current fail-rate trend by line or time period?

This app solves that by combining a controlled inspection-entry workflow with audit-friendly storage and an operations dashboard.

## What The Application Does

- Captures inspection records with component ID, line, inspector, date, shift, result, and comments
- Validates inspection input, including component ID formatting and fail or defect consistency
- Stores traceable inspection history in SQLite or PostgreSQL
- Shows recurring-defect analysis and weekly fail-rate trends
- Preserves user actions through audit logging and role-aware access

## Tech Stack

- Python
- Streamlit
- Pandas
- Plotly
- SQLAlchemy
- SQLite or PostgreSQL
- Docker, nginx, GitHub Actions

## Architecture Highlights

- Environment-driven configuration with file-based secrets support
- Explicit migration and operations commands through `ops.py`
- Healthcheck, backup, and restore commands built into the repo
- Separate nginx reverse-proxy and app container configuration
- Trusted-proxy authentication support for later SSO integration

## Architecture Diagram

```mermaid
flowchart LR
    A["Inspector / Operator"] --> B["Streamlit Inspection App"]
    B --> C["Validation Rules"]
    B --> D["Inspection Records DB"]
    B --> E["Audit Log"]
    D --> F["Quality KPIs"]
    D --> G["Component Trace History"]
```

## Why This Is A Strong Portfolio Project

- Shows practical understanding of quality assurance and traceability workflows
- Demonstrates that I can build more than dashboards by combining forms, rules, persistence, and auditability
- Reflects production-minded engineering through migrations, backups, healthchecks, and deployment assets
- Maps well to manufacturing, MRO, QA, and operations-focused software roles

## Portfolio Screenshots

![Digital Inspection dashboard](assets/dashboard-overview.png)

Additional capture ideas are listed in [assets/README.md](assets/README.md).

## Run Locally

```bash
pip install -r requirements.txt
python3 ops.py migrate
streamlit run app.py
```

## Test

```bash
pip install -r requirements-dev.txt
python3 -m pytest -q
```

## Deploy

```bash
mkdir -p secrets backups logs
cp .env.example .env
docker compose up --build
```

## Operations

```bash
python3 ops.py healthcheck
python3 ops.py backup --output-dir backups
python3 ops.py restore --input backups/<backup-file>
```

## Repo Includes

- `app.py` for the Streamlit application
- `ops.py` for migrations, healthchecks, backup, and restore
- `.github/workflows/ci.yml` for CI validation
- `docker-compose.yml` for app, database, and nginx services
- `secrets/README.md` for secret-file setup

## Production Notes

- Set `APP_ADMIN_PASSWORD_FILE` and `DATABASE_URL_FILE` with mounted secret files instead of raw passwords
- Set `APP_TRUSTED_AUTH_HEADER` if the app sits behind `oauth2-proxy`, `Authelia`, or another SSO-capable reverse proxy
- Keep `APP_SEED_DEMO_DATA=false` in production

## Still Missing For Live Rollout

- Deployment target and real PostgreSQL secrets: provision your VM, container host, or Kubernetes cluster, then replace the example values in `secrets/` and point `DATABASE_URL_FILE` to the live database
- TLS and domain: terminate HTTPS at nginx or your cloud ingress, mount real certificates, and update DNS before exposing the app externally
- Enterprise SSO wiring: deploy `oauth2-proxy`, `Authelia`, or your IdP gateway and map its headers to `APP_TRUSTED_AUTH_*`
- Monitoring and alerting: forward logs to Loki or ELK, scrape healthchecks with Prometheus, and route failures to Teams, email, or PagerDuty
- Scheduled backups and restore drills: run `python3 ops.py backup` from cron or CI, copy the artifacts off-host, and test `restore` on a staging database regularly
- Automatic deployment: extend `.github/workflows/ci.yml` with a deploy job for your target server or cluster
- Quality evidence workflow: add attachment storage for photos or measurement files and create CAPA or NCR steps after failed inspections
- ERP or MES integration: sync component master data and publish approved inspection results back into the upstream production system
