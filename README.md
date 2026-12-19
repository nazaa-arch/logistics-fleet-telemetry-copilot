# Logistics & Fleet Telemetry AI Copilot

[![CI](https://github.com/nazaa-arch/logistics-fleet-telemetry-copilot/actions/workflows/ci.yml/badge.svg)](https://github.com/nazaa-arch/logistics-fleet-telemetry-copilot/actions/workflows/ci.yml) ![Update](https://img.shields.io/badge/label-update%20%7C%202026--12--19-2ea44f) ![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)

A Python + Next.js fleet telemetry copilot for **route analytics**, **shipment anomaly detection**, and **SCOR (Supply Chain Operations Reference) performance summaries**—modeled around real-world port-to-warehouse logistics corridors in **Surabaya & East Java** (*Pelabuhan Tanjung Perak*, *Rungkut SIER*, *Gresik KIG*, *Pasuruan PIER*, *Waru Sidoarjo*, and *Malang*).

## Key Features

- **Zero-Dependency Python Telemetry Engine (`fleet_copilot`)**: Uses Python standard library only (`csv`, `json`, `math`, `dataclasses`, `datetime`, `argparse`) for deterministic, high-speed telemetry processing.
- **Corridor Route Analytics**: Haversine GPS distance calculation, average/peak speeds, active vs. engine-idle hours, idle fuel waste (liters & IDR), port/hub gate dwell times, on-time SLA rates, and composite route efficiency scores (`0–100`).
- **Multi-Signal Anomaly Detector**:
  - `cold_chain_excursion`: Reefer cargo temperature breaches (`critical` / `high`).
  - `route_deviation`: Corridor / geofence drift beyond allowed radius.
  - `excessive_idle`: Unscheduled engine idling outside authorized port/depot dwell zones.
  - `overspeed` & `harsh_deceleration`: Corridor speed limit violations and sudden braking events.
  - `fuel_efficiency_drop`: Abnormal km/L degradation vs. vehicle baseline.
  - `sla_delay`: Late arrival past SLA deadline.
- **SCOR Performance Scorecard & AI Copilot Q&A**:
  - Computes **Reliability** (Perfect Order Fulfillment %, OTIF %, Damage-Free %), **Responsiveness** (Order Cycle Time, Hub Dwell), **Agility** (Reroute Readiness), **Cost** (IDR/km, Total Fuel Cost, Idle Fuel Waste), and **Asset Management** (Fleet Utilization %).
  - Generates executive briefings and answers natural-language operational queries via CLI (`ask`) and the web dashboard.
- **Next.js / TypeScript Dashboard (`src/`)**: Ready-to-run interactive UI mirroring the Python engine with SCOR KPI cards, responsive corridor table, severity-filtered anomaly feed, and interactive Copilot Q&A.

## Repository Structure

```text
logistics-fleet-telemetry-copilot/
├── fleet_copilot/
│   ├── __init__.py
│   ├── __main__.py
│   ├── anomaly_detector.py   # Multi-signal telemetry & cold-chain anomaly rules
│   ├── cli.py                # CLI entrypoint (`python -m fleet_copilot`)
│   ├── ingest.py             # JSON/CSV loaders & Surabaya fleet demo dataset
│   ├── models.py             # Typed dataclasses for pings, shipments, SCOR, alerts
│   ├── route_analytics.py    # Haversine distance, idle burn, route efficiency
│   └── scor.py               # SCOR scorecard + CopilotAdvisor Q&A
├── src/
│   ├── app/
│   │   ├── globals.css
│   │   ├── layout.tsx
│   │   └── page.tsx          # Interactive Next.js Fleet Telemetry Copilot UI
│   └── lib/
│       ├── sampleData.ts     # Surabaya corridor sample data
│       ├── telemetryEngine.ts# TypeScript mirror of analytics, anomaly & SCOR logic
│       └── types.ts
├── tests/                    # Python unittest suite
├── data/                     # Sample JSON/CSV shipment & telemetry files
├── package.json
├── tsconfig.json
├── next.config.ts
├── LICENSE
└── README.md
```

## Quick Start

### 1. Python CLI (Zero External Dependencies)

Requires Python 3.10+.

```bash
# Run full executive analysis on the built-in Surabaya corridor demo dataset
python -m fleet_copilot analyze --demo

# Export JSON report or filter critical anomalies
python -m fleet_copilot anomalies --demo --severity critical --format json

# Print SCOR performance scorecard
python -m fleet_copilot scor --demo

# Ask the Copilot natural-language questions
python -m fleet_copilot ask --demo "Which route has the highest idle fuel waste?"
python -m fleet_copilot ask --demo "List critical cold-chain alerts"

# Analyze your own shipments JSON + telemetry CSV/JSON
python -m fleet_copilot analyze --shipments data/sample_shipments.json --telemetry data/sample_telemetry.csv

# Export telemetry snapshot for the Next.js frontend
python -m fleet_copilot export-web --demo --out src/data/telemetry-snapshot.json
```

### 2. Running Python Unit Tests

```bash
python -m unittest discover -s tests -v
```

### 3. Next.js Web Dashboard

```bash
npm install
npm run dev
```

Open `http://localhost:3000` to explore the SCOR scorecard, corridor route analytics table, anomaly detection feed, and interactive Copilot Q&A panel.

## License

MIT License — Copyright (c) 2026 Muhammad Naza Firmansyah. See [LICENSE](LICENSE).
