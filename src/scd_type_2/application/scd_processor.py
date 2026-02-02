from dataclasses import fields
from typing import Any
from scd_type_2.core.abc.abc import (
    GenericColumn,
    SCDColumns,
    SnapshotRepository,
    TargetTable,
)
from scd_type_2.core.abc.processing import DataReader, DataWriter
from scd_type_2.core.context import ProjectContext
import logging
import pyarrow as pa
from datetime import datetime, timezone

from scd_type_2.core.path import get_versioned_data_dir


def create_arrow_columns_from_generic(
    context: ProjectContext,
    scd_columns: SCDColumns,
    row_count: int,
) -> list[tuple[pa.Field[Any], pa.Array[Any]]]:
    """Create PyArrow Fields from GenericColumn definitions.

    Args:
        scd_columns: SCDColumns instance defining the columns.

    Returns:
        List of PyArrow Field instances.
    """
    logger = context.main_logger.getChild("create_arrow_columns_from_generic")

    scd_cols: list[tuple[pa.Field[Any], pa.Array[Any]]] = []

    for f in fields(scd_columns):
        scd_columns_field: GenericColumn[Any] = getattr(scd_columns, f.name)
        field_type: pa.DataType | None = None
        field: pa.Field[Any] | None = None

        if scd_columns_field.python_type is datetime:
            field_type = pa.timestamp("s", tz="UTC")
            field = pa.field(
                scd_columns_field.name,
                field_type,
                nullable=scd_columns_field.nullable,
            )

        else:
            field_type = pa.type_for_alias(scd_columns_field.python_type.__name__)
            field = pa.field(
                scd_columns_field.name,
                field_type,
                nullable=scd_columns_field.nullable,
            )

        arrow_default_value = pa.nulls(row_count, type=field_type)

        if scd_columns_field.default_value is not None:
            logger.debug(
                "Using default value %s for field %s of type %s",
                scd_columns_field.default_value,
                scd_columns_field.name,
                type(scd_columns_field.default_value),
            )
            arrow_default_value = pa.array(
                [scd_columns_field.default_value] * row_count,
                type=field_type,
            )

        scd_cols.append((field, arrow_default_value))
    return scd_cols


class VersioningProcessor:
    def __init__(
        self,
        context: ProjectContext,
        repository: SnapshotRepository,
        reader: DataReader,
        writer: DataWriter,
        target_table_config: TargetTable,
    ) -> None:
        self._repository = repository
        self._reader = reader
        self._writer = writer
        self._context = context
        self._target_table_config = target_table_config
        self._logger = context.main_logger.getChild(self.__class__.__name__)

    def initialise_first_ingestion(self) -> None:
        """Initialise SCD Type 2 processing for the first ingestion.

        This function sets up the necessary structures and data for
        the first time SCD Type 2 processing is run on a dataset.

        Args:
            repository: The snapshot repository to initialise.
        """

        self._logger.info(
            "Initialising first ingestion for table %s", self._target_table_config.name
        )

        marker = self._repository.read_marker()
        snapshot_timestamp = marker.first_snapshot_file_name.timestamp
        first_snapshot_path = (
            self._repository.directory / marker.first_snapshot_file_name.file_name
        )

        snapshot_df = self._reader.read(first_snapshot_path)
        snapshot_len = snapshot_df.num_rows
        self._logger.info("Read first snapshot with %d rows", snapshot_len)

        scd_columns = create_arrow_columns_from_generic(
            self._context,
            self._target_table_config.scd_columns.with_default_start_from(
                snapshot_timestamp
            ),
            snapshot_len,
        )

        for field, arrow_default_value in scd_columns:
            snapshot_df = snapshot_df.append_column(
                field,
                column=arrow_default_value,
            )

        import polars as pl

        self._logger.debug(pl.from_arrow(snapshot_df))
        self._logger.debug(snapshot_df.schema)
        # snapshot_df = snapshot_df.with_columns(*scd_cols)
        # snapshot_df.show(limit=-1)

        table_uri = get_versioned_data_dir() / self._target_table_config.name
        if table_uri.exists() and table_uri.is_dir():
            self._logger.warning(
                "Versioned data directory %s already exists. Overwriting.", table_uri
            )
        self._writer.write(snapshot_df, table_uri, mode="overwrite")

    def process_snapshots(self) -> None:
        marker = self._repository.read_marker()

        if marker.current_snapshot_file_name is None:
            self._logger.info("No new snapshots to process.")
            return

        if marker.is_first_ingestion:
            print("First ingestion detected. Initializing SCD Type 2 processing.")
            initialise_first_ingestion(
                self._context, self._repository, self._target_table_config
            )

        # perform_scd_type_2(self._context, self._repository)
