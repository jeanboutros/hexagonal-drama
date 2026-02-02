# Hexagonal Drama 

> [!WARNING]
> **This project is in early draft stage.** It's a weekend discovery/learning project and is not intended for production use.

A Python implementation of [Slowly Changing Dimension Type 2](https://en.wikipedia.org/wiki/Slowly_changing_dimension#Type_2:_add_new_row) (SCD2) for tracking historical changes in data.

## What it does

- Processes timestamped CSV snapshots of source data
- Detects new, changed, and unchanged records
- Maintains full history with `valid_from`, `valid_to`, and `is_current` columns
- Outputs to Delta Lake format

## Architecture

Built with **Hexagonal Architecture** (Ports & Adapters) — business logic is isolated from I/O concerns.

```
                    ┌─────────────────────────────────┐
                    │        Application Core         │
                    │   (SCD2 logic, pure functions)  │
                    └─────────────────────────────────┘
                                   │
                         PyArrow Table (interchange)
                                   │
        ┌──────────────────────────┼──────────────────────────┐
        ▼                          ▼                          ▼
   ┌─────────┐              ┌─────────────┐             ┌──────────┐
   │  Input  │              │  DataFrame  │             │  Output  │
   │  Ports  │              │   Adapter   │             │  Ports   │
   └─────────┘              └─────────────┘             └──────────┘
        │                          │                          │
   ┌────┴────┐              ┌──────┴──────┐             ┌─────┴─────┐
   │ CSV     │              │ Polars      │             │ Delta Lake│
   │ Parquet │              │ Pandas      │             │ PostgreSQL│
   │ S3      │              │ DuckDB      │             │ CSV       │
   │ DB      │              │ ...         │             │ Parquet   │
   └─────────┘              └─────────────┘             └───────────┘
```

**PyArrow** is the neutral interchange format. Any library that can produce/consume Arrow tables works.

```
src/scd_type_2/
├── core/              # Ports: SnapshotRepository, DataReader, DataWriter
├── application/       # Use cases: VersioningProcessor (depends only on ports)
├── infrastructure/    # Adapters: Polars, Delta Lake, filesystem implementations
└── fakes.py           # Synthetic data generation for testing
```

### Extensibility

| Layer | Swap Example |
|-------|--------------|
| **Input** | CSV → Parquet, S3, Kafka, database |
| **Processing** | Polars → Pandas, DuckDB, cuDF |
| **Output** | Delta Lake → PostgreSQL, Iceberg, BigQuery |

Implement the port interface, inject at composition root — no business logic changes required.

## Stack

- Python 3.14+
- [Polars](https://pola.rs/) — DataFrame operations
- [PyArrow](https://arrow.apache.org/docs/python/) — data interchange
- [Delta Lake](https://delta-io.github.io/delta-rs/) — versioned output

## Quick Start

```bash
# Clone and setup
git clone <repo>
cd scd-type-2
uv sync

# Generate fake snapshot data
uv run python -c "from scd_type_2.fakes import reset_and_generate_sample_data; reset_and_generate_sample_data()"

# Run SCD2 processing
uv run python -m scd_type_2

# Inspect output with DuckDB
duckdb -c "SELECT * FROM delta_scan('data/versioned_data/agent_tasks')"
```

## License

MIT
