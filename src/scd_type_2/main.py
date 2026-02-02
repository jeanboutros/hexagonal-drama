"""SCD Type 2 processing module.

This module orchestrates SCD Type 2 change detection and history tracking.
"""

from venv import logger
import polars as pl

from scd_type_2.application.scd_processor import VersioningProcessor
from scd_type_2.core.abc import SnapshotRepository, TargetTable
from scd_type_2.core.context import ProjectContext
from scd_type_2.core.loggingz import initialise_root_logger
from scd_type_2.core.path import get_snapshots_dir
from scd_type_2.infrastructure.readers.polars_reader import PolarsCSVReader
from scd_type_2.infrastructure.readers.polars_writer import DeltaLakeWriter
from scd_type_2.infrastructure.repositories import FileSystemSnapshotRepository
from deltalake import DeltaTable


def create_snapshot_repository(table_name: str) -> SnapshotRepository:
    """Factory function to create a snapshot repository.

    Creates a FileSystemSnapshotRepository configured for the given table.
    This factory allows the implementation to be swapped without changing
    calling code.

    Args:
        table_name: The table to create a repository for.

    Returns:
        A configured SnapshotRepository instance.

    Example:
        >>> repo = create_snapshot_repository("agent_tasks")
        >>> marker = repo.read_marker()
    """
    return FileSystemSnapshotRepository(
        table_name=table_name,
        base_dir=get_snapshots_dir(),
    )


def init_polars() -> None:
    """Initialize Polars settings for optimal performance."""
    pl.Config.set_tbl_width_chars(-1)
    pl.Config.set_tbl_cols(-1)


def main():
    """Entry point demonstrating repository usage."""
    init_polars()
    initialise_root_logger(level="DEBUG", environment="development")

    project_context = ProjectContext()

    logger = project_context.main_logger.getChild("main")
    logger.info("Project root at %s", project_context.project_root)

    repo = create_snapshot_repository("agent_tasks")
    marker = repo.read_marker()
    logger.debug(f"First: {marker.first_snapshot_file_name}")
    logger.debug(f"Current: {marker.current_snapshot_file_name}")
    logger.debug(f"Last: {marker.last_snapshot_file_name}")

    target_table_config = TargetTable(name="agent_tasks", primary_keys=["id"])
    versioning_processor = VersioningProcessor(
        repository=repo,
        reader=PolarsCSVReader(),
        writer=DeltaLakeWriter(),
        context=project_context,
        target_table_config=target_table_config,
    )
    versioning_processor.initialise_first_ingestion()

    # Read the Delta Lake table and print its metadata and data

    delta_path = (
        project_context.project_root / "data" / "versioned_data" / "agent_tasks"
    )
    dt = DeltaTable(str(delta_path))

    l = dt.vacuum(full=True, retention_hours=0, enforce_retention_duration=False)

    for _l in l:
        logger.info("Vacuum removed file: %s", _l)

    logger.info("Delta table version: %s", dt.version())
    logger.info("Delta table schema: %s", dt.schema())
    logger.info("Delta table metadata: %s", dt.metadata())
    logger.info(
        "Delta table metadata: %s",
        dt.metadata().configuration.get("Last Load Timestamp"),
    )

    df = pl.read_delta(str(delta_path))
    df.show(limit=-1)
    # import polars as pl

    # snapshot_path = repo.directory / snapshot.filename
    # df = pl.read_csv(snapshot_path, try_parse_dates=True)
    # df.show(limit=-1)
