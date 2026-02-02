from datetime import datetime, timezone
from typing import Any
from scd_type_2.core.abc.processing import DataWriter, DatasetSourceType, WriteMode
from deltalake import DeltaTable, write_deltalake
from deltalake.table import TableAlterer
import pyarrow as pa


class DeltaLakeWriterValidator:
    """Validator class for Delta Lake writing operations."""

    @staticmethod
    def validate_destination(destination: DatasetSourceType) -> None:
        """Validate that the destination is a valid Delta Lake table path.

        Args:
            destination: Path to the Delta Lake table.
        Raises:
            ValueError: If the destination is not a valid Delta Lake table path.
        """
        try:
            DeltaTable(destination)
        except Exception as e:
            raise ValueError(f"Invalid Delta Lake table path: {destination}") from e

    @staticmethod
    def validate_mode(mode: WriteMode) -> None:
        """Validate the write mode.

        Args:
            mode: Write mode to validate.
        Raises:
            ValueError: If the mode is not supported.
        """
        supported_modes = {"error", "append", "ignore", "overwrite"}

        if mode not in supported_modes:
            raise ValueError(
                f"Unsupported write mode: {mode}. Supported modes are: {supported_modes}"
            )

    @staticmethod
    def validate_schema_mode(schema_mode: str | None) -> None:
        """Validate the schema mode.

        Args:
            schema_mode: Schema mode to validate.
        Raises:
            ValueError: If the schema mode is not supported.
        """
        supported_schema_modes = {"merge", "overwrite", None}

        if schema_mode not in supported_schema_modes:
            raise ValueError(
                f"Unsupported schema mode: {schema_mode}. Supported modes are: {supported_schema_modes}"
            )


class DeltaLakeWriter(DataWriter):
    """Data writer implementation for Delta Lake format using Polars."""

    def write(
        self,
        data: pa.Table,
        destination: DatasetSourceType,
        mode: WriteMode = "overwrite",
    ) -> None:
        """Write a Polars DataFrame to a Delta Lake table.

        Args:
            data: Polars DataFrame to write.
            destination: Path to the Delta Lake table.
        """

        configuration = {
            "delta.enableChangeDataFeed": "true",
            "delta.logRetentionDuration": f"interval 3650 days",
            "delta.deletedFileRetentionDuration": f"interval 3650 days",
            "delta.autoOptimize.optimizeWrite": "true",
            "delta.autoOptimize.autoCompact": "true",
            "delta.tuneFileSizesForRewrites": "true",
            "delta.targetFileSize": "134217728",  # 128MB files
        }

        write_deltalake(
            destination,
            data,
            mode=mode,
            configuration=configuration,
            schema_mode="merge",
        )

        dt = DeltaTable(destination)
        TableAlterer(dt).set_table_properties(
            {
                "Last Load Timestamp": datetime.now(tz=timezone.utc).isoformat(
                    sep="T", timespec="seconds"
                )
            },
            raise_if_not_exists=False,
        )
