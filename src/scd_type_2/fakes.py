"""Fake data generation utilities for SCD Type 2 demonstrations.

This module provides functions to generate synthetic task data
for testing and demonstrating Slowly Changing Dimension Type 2 patterns.
"""

from datetime import datetime, timedelta
from enum import StrEnum
from pathlib import Path
from random import Random
from typing import NamedTuple

import polars as pl
from scd_type_2.core import _get_project_root

DATA_FOLDER = _get_project_root() / "data"


class TaskStatus(StrEnum):
    """Represents the lifecycle status of a task."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TaskTimestamps(NamedTuple):
    """Timestamps associated with a task's lifecycle.

    Attributes:
        created_at: When the task was created.
        started_at: When work on the task began (None if not started).
        completed_at: When the task was finished (None if not completed).
    """

    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


def _generate_task_timestamps(
    status: TaskStatus,
    base_time: datetime,
    rng: Random,
) -> TaskTimestamps:
    """Generate consistent timestamps based on task status.

    Args:
        status: The current status of the task.
        base_time: Reference time for generating relative timestamps.
        rng: Random number generator for reproducibility.

    Returns:
        TaskTimestamps with appropriate values based on status.

    Example:
        >>> from random import Random
        >>> rng = Random(42)
        >>> base = datetime(2026, 1, 1, 12, 0, 0)
        >>> ts = _generate_task_timestamps(TaskStatus.COMPLETED, base, rng)
        >>> ts.created_at <= ts.started_at <= ts.completed_at
        True
    """
    created_at = base_time - timedelta(days=rng.randint(1, 30))

    if status == TaskStatus.PENDING:
        return TaskTimestamps(created_at=created_at, started_at=None, completed_at=None)

    started_at = created_at + timedelta(hours=rng.randint(1, 48))

    if status == TaskStatus.IN_PROGRESS:
        return TaskTimestamps(
            created_at=created_at, started_at=started_at, completed_at=None
        )

    # COMPLETED or CANCELLED
    completed_at = started_at + timedelta(hours=rng.randint(1, 72))
    return TaskTimestamps(
        created_at=created_at, started_at=started_at, completed_at=completed_at
    )


def create_fake_task_data(
    num_rows: int = 100,
    num_agents: int = 5,
    seed: int | None = None,
) -> pl.DataFrame:
    """Generate a Polars DataFrame with fake task data.

    Creates synthetic task records suitable for demonstrating
    Slowly Changing Dimension Type 2 patterns. Each task has an ID,
    assigned agent, title, status, and lifecycle timestamps.

    Args:
        num_rows: Number of task records to generate. Defaults to 100.
        num_agents: Number of distinct agents to distribute tasks among. Defaults to 5.
        seed: Random seed for reproducibility. If None, results are non-deterministic.

    Returns:
        A Polars DataFrame with columns:
            - id: Unique task identifier (Int64)
            - agent_id: Agent assigned to the task (Int64)
            - task_title: Descriptive task name (String)
            - task_status: Current status (String, see TaskStatus)
            - task_created_at: Creation timestamp (Datetime)
            - task_started_at: Start timestamp or null (Datetime)
            - task_completed_at: Completion timestamp or null (Datetime)

    Raises:
        ValueError: If num_rows < 1 or num_agents < 1.

    Example:
        >>> df = create_fake_task_data(num_rows=10, num_agents=2, seed=42)
        >>> df.shape
        (10, 7)
        >>> df.columns
        ['id', 'agent_id', 'task_title', 'task_status', 'task_created_at', 'task_started_at', 'task_completed_at']
        >>> df["task_status"].unique().to_list()  # doctest: +SKIP
        ['pending', 'in_progress', 'completed', 'cancelled']
    """
    if num_rows < 1:
        raise ValueError("num_rows must be at least 1")
    if num_agents < 1:
        raise ValueError("num_agents must be at least 1")

    rng = Random(seed)
    base_time = datetime(2026, 1, 15, 12, 0, 0)
    statuses = list(TaskStatus)
    task_verbs = [
        "Review",
        "Implement",
        "Fix",
        "Update",
        "Test",
        "Deploy",
        "Analyze",
        "Document",
    ]
    task_nouns = [
        "feature",
        "bug",
        "module",
        "API",
        "database",
        "pipeline",
        "report",
        "dashboard",
    ]

    ids: list[int] = []
    agent_ids: list[int] = []
    titles: list[str] = []
    status_values: list[str] = []
    created_at_values: list[datetime] = []
    started_at_values: list[datetime | None] = []
    completed_at_values: list[datetime | None] = []

    for i in range(1, num_rows + 1):
        status = rng.choice(statuses)
        timestamps = _generate_task_timestamps(status, base_time, rng)

        ids.append(i)
        agent_ids.append(rng.randint(1, num_agents))
        titles.append(f"{rng.choice(task_verbs)} {rng.choice(task_nouns)} #{i}")
        status_values.append(status.value)
        created_at_values.append(timestamps.created_at)
        started_at_values.append(timestamps.started_at)
        completed_at_values.append(timestamps.completed_at)

    return pl.DataFrame(
        {
            "id": ids,
            "agent_id": agent_ids,
            "task_title": titles,
            "task_status": status_values,
            "task_created_at": created_at_values,
            "task_started_at": started_at_values,
            "task_completed_at": completed_at_values,
        }
    )


def evolve_task_data(
    df: pl.DataFrame,
    seed: int | None = None,
) -> pl.DataFrame:
    """Randomly evolve task records by advancing their lifecycle state.

    Finds tasks that are either PENDING or IN_PROGRESS and randomly
    advances a subset of them to the next state:
    - PENDING → IN_PROGRESS (adds task_started_at)
    - IN_PROGRESS → COMPLETED or CANCELLED (adds task_completed_at)

    This simulates real-world task progression and is useful for
    demonstrating SCD Type 2 change detection.

    Args:
        df: A DataFrame generated by create_fake_task_data or a previous
            call to evolve_task_data.
        seed: Random seed for reproducibility. If None, results are non-deterministic.

    Returns:
        A new DataFrame with some task records advanced to their next state.
        If no records are eligible for evolution, returns the original DataFrame.

    Example:
        >>> df = create_fake_task_data(num_rows=10, seed=42)
        >>> pending_count = df.filter(pl.col("task_status") == "pending").height
        >>> evolved = evolve_task_data(df, seed=123)
        >>> new_pending = evolved.filter(pl.col("task_status") == "pending").height
        >>> new_pending <= pending_count  # Some may have progressed
        True
    """
    rng = Random(seed)

    # Find indices of records eligible for evolution
    pending_mask = df["task_status"] == TaskStatus.PENDING.value
    in_progress_mask = df["task_status"] == TaskStatus.IN_PROGRESS.value
    eligible_mask = pending_mask | in_progress_mask

    eligible_indices = df.with_row_index("_idx").filter(eligible_mask)["_idx"].to_list()

    if not eligible_indices:
        return df

    # Select a random subset to evolve (at least 1, up to all eligible)
    num_to_evolve = rng.randint(1, len(eligible_indices))
    indices_to_evolve = set(rng.sample(eligible_indices, num_to_evolve))

    # Build updated columns
    new_statuses: list[str] = []
    new_started_at: list[datetime | None] = []
    new_completed_at: list[datetime | None] = []

    for idx in range(df.height):
        row = df.row(idx, named=True)
        current_status = row["task_status"]
        started_at = row["task_started_at"]
        completed_at = row["task_completed_at"]

        if idx in indices_to_evolve:
            if current_status == TaskStatus.PENDING.value:
                # Advance PENDING → IN_PROGRESS
                created_at = row["task_created_at"]
                new_started = created_at + timedelta(hours=rng.randint(1, 48))
                new_statuses.append(TaskStatus.IN_PROGRESS.value)
                new_started_at.append(new_started)
                new_completed_at.append(None)

            elif current_status == TaskStatus.IN_PROGRESS.value:
                # Advance IN_PROGRESS → COMPLETED or CANCELLED
                final_status = rng.choice([TaskStatus.COMPLETED, TaskStatus.CANCELLED])
                new_completed = started_at + timedelta(hours=rng.randint(1, 72))
                new_statuses.append(final_status.value)
                new_started_at.append(started_at)
                new_completed_at.append(new_completed)
            else:
                # Should not reach here, but preserve original
                new_statuses.append(current_status)
                new_started_at.append(started_at)
                new_completed_at.append(completed_at)
        else:
            # No change
            new_statuses.append(current_status)
            new_started_at.append(started_at)
            new_completed_at.append(completed_at)

    return df.with_columns(
        pl.Series("task_status", new_statuses),
        pl.Series("task_started_at", new_started_at),
        pl.Series("task_completed_at", new_completed_at),
    )


def _generate_snapshot_filename(snapshot_time: datetime) -> str:
    """Generate a filename from a snapshot timestamp.

    Args:
        snapshot_time: The simulated timestamp for this snapshot.

    Returns:
        Filename in format YYYYMMDDTHHmmss__agent_tasks.csv

    Example:
        >>> from datetime import datetime
        >>> ts = datetime(2026, 1, 15, 14, 30, 0)
        >>> _generate_snapshot_filename(ts)
        '20260115T143000__agent_tasks.csv'
    """
    return snapshot_time.strftime("%Y%m%dT%H%M%S") + "__agent_tasks.csv"


def _has_evolvable_records(df: pl.DataFrame) -> bool:
    """Check if DataFrame contains records that can still evolve.

    Args:
        df: DataFrame to check.

    Returns:
        True if there are PENDING or IN_PROGRESS records.

    Example:
        >>> df = create_fake_task_data(num_rows=5, seed=42)
        >>> _has_evolvable_records(df)
        True
    """
    pending_count = df.filter(pl.col("task_status") == TaskStatus.PENDING.value).height
    in_progress_count = df.filter(
        pl.col("task_status") == TaskStatus.IN_PROGRESS.value
    ).height
    return (pending_count + in_progress_count) > 0


def generate_and_evolve_task_snapshots(
    num_rows: int = 100,
    num_agents: int = 5,
    seed: int | None = None,
) -> list[Path]:
    """Generate task data and evolve it until all tasks reach terminal state.

    Creates an initial dataset, saves it as CSV, then repeatedly evolves
    the data and saves each snapshot until no more changes can be made
    (all tasks are COMPLETED or CANCELLED).

    Each snapshot is saved with a timestamp-based filename in the data folder.

    Args:
        num_rows: Number of task records to generate initially. Defaults to 100.
        num_agents: Number of distinct agents. Defaults to 5.
        seed: Random seed for reproducibility. If None, results are non-deterministic.

    Returns:
        List of Paths to the generated CSV files in chronological order.

    Raises:
        ValueError: If num_rows < 1 or num_agents < 1.

    Example:
        >>> paths = generate_and_evolve_task_snapshots(num_rows=5, seed=42)
        >>> len(paths) >= 1
        True
        >>> all(p.suffix == ".csv" for p in paths)
        True
    """
    snapshots_path = DATA_FOLDER / "agent_tasks"

    rng = Random(seed)
    generated_files: list[Path] = []

    # Simulate snapshots starting from a base time, incrementing by hours
    snapshot_time = datetime(2026, 1, 15, 8, 0, 0)
    snapshot_interval = timedelta(hours=rng.randint(1, 24) if seed is None else 6)

    # Generate initial data
    df = create_fake_task_data(num_rows=num_rows, num_agents=num_agents, seed=seed)

    # Save initial snapshot
    initial_path = snapshots_path / _generate_snapshot_filename(snapshot_time)
    df.write_csv(initial_path, datetime_format="%Y-%m-%dT%H:%M:%SZ")
    generated_files.append(initial_path)
    snapshot_time += snapshot_interval

    # Evolve until no more changes possible
    while _has_evolvable_records(df):
        # Use a new seed derived from the original for each evolution
        evolution_seed = rng.randint(0, 2**31 - 1) if seed is not None else None
        evolved_df = evolve_task_data(df, seed=evolution_seed)

        # Check if any actual changes were made
        if evolved_df.equals(df):
            break

        df = evolved_df

        # Save this evolution snapshot
        snapshot_path = snapshots_path / _generate_snapshot_filename(snapshot_time)
        df.write_csv(snapshot_path, datetime_format="%Y-%m-%dT%H:%M:%SZ")
        generated_files.append(snapshot_path)
        snapshot_time += snapshot_interval

    return generated_files


def reset_and_generate_sample_data() -> list[Path]:
    """Delete all files in data folder and generate sample task evolution data.

    This is a convenience function that:
    1. Removes all existing files from the data folder
    2. Generates 10 task records and evolves them to completion

    Returns:
        List of Paths to the newly generated CSV files.

    Example:
        >>> paths = reset_and_generate_sample_data()
        >>> len(paths) >= 1
        True

    To run this function:
        ```bash
        source .venv/bin/activate && python -c "
        from scd_type_2.fakes import reset_and_generate_sample_data, DATA_FOLDER

        print('Generating sample data with simulated hourly snapshots...')
        paths = reset_and_generate_sample_data()
        print(f'\nGenerated {len(paths)} snapshots:')
        for p in paths:
            print(f'  - {p.name}')
        "
        ```
    """
    # Ensure data folder exists
    snapshots_path = DATA_FOLDER / "agent_tasks"
    snapshots_path.mkdir(parents=True, exist_ok=True)

    # Delete all files in data folder
    for file_path in snapshots_path.iterdir():
        if file_path.is_file():
            file_path.unlink()

    # Generate and evolve with 10 rows
    return generate_and_evolve_task_snapshots(num_rows=11, seed=None)


if __name__ == "__main__":
    print("Generating sample data with simulated hourly snapshots...")
    paths = reset_and_generate_sample_data()
    print(f"\nGenerated {len(paths)} snapshots:")
    for p in paths:
        print(f"  - {p.name}")
