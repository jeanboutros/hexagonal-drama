"""Abstract base classes and protocols for the SCD Type 2 system.

This module defines the contracts that implementations must follow.
It contains no external dependencies beyond the standard library.
"""

from abc import ABC, abstractmethod
from collections.abc import Iterator
from dataclasses import dataclass, field, fields, replace
from datetime import datetime
from json import load
import logging
from os import name, sep
from re import S
import time
from tkinter import NO
from typing import NamedTuple, Self
from pathlib import Path
from datetime import datetime, timezone


class SnapshotEntry(NamedTuple):
    """A snapshot file with its extracted timestamp.

    Attributes:
        timestamp: The snapshot timestamp extracted from the filename.
        filename: The snapshot filename (not the full path).

    Example:
        >>> entry = SnapshotEntry(
        ...     timestamp=datetime(2026, 1, 15, 8, 0),
        ...     filename="20260115T080000__agent_tasks.csv",
        ... )
        >>> entry.filename
        '20260115T080000__agent_tasks.csv'
    """

    timestamp: datetime
    filename: str


class SnapshotFileName(NamedTuple):
    """Components of a snapshot filename.

    Attributes:
        timestamp: The timestamp part of the filename.
        table_name: The table name part of the filename.

    Example:
        >>> fname = SnapshotFileName(
        ...     timestamp="20260115T080000",
        ...     table_name="agent_tasks",
        ... )
        >>> fname.table_name
        'agent_tasks'
    """

    file_name: str
    separator: str = "__"
    file_path: Path | None = None

    @property
    def timestamp(self) -> datetime:
        """Get the timestamp part of the filename.

        Returns:
            The timestamp string extracted from the filename.

        Example:
            >>> fname = SnapshotFileName("20260115T080000__agent_tasks.csv")
            >>> fname.timestamp
            datetime.datetime(2026, 1, 15, 8, 0, tzinfo=datetime.timezone.utc)
        """
        dt = self.file_name.split("__")[0]
        return datetime.strptime(dt, "%Y%m%dT%H%M%S").replace(tzinfo=timezone.utc)

    @property
    def table_name(self) -> str:
        """Get the table name part of the filename.

        Returns:
            The table name string extracted from the filename.

        Example:
            >>> fname = SnapshotFileName("20260115T080000__agent_tasks.csv")
            >>> fname.table_name
            'agent_tasks'
        """
        return self.file_name.split("__")[1].split(".")[0]

    def __str__(self) -> str:
        return self.file_name

    def __repr__(self) -> str:
        return self.file_name


class SnapshotMarker(NamedTuple):
    """Markers for snapshot processing boundaries.

    Used to track progress through a sequence of snapshots during
    SCD Type 2 processing.

    Attributes:
        first_snapshot_file_name: Earliest snapshot file in the sequence.
        current_snapshot_file_name: Next snapshot to process (None if all processed).
        last_snapshot_file_name: Most recent snapshot file in the sequence.

    Example:
        >>> marker = SnapshotMarker(
        ...     first_snapshot_file_name="20260115T080000__tasks.csv",
        ...     current_snapshot_file_name="20260116T080000__tasks.csv",
        ...     last_snapshot_file_name="20260117T080000__tasks.csv",
        ... )
        >>> marker.current_snapshot_file_name
        '20260116T080000__tasks.csv'
        >>> marker.is_first_ingestion
        False
    """

    first_snapshot_file_name: SnapshotFileName
    current_snapshot_file_name: SnapshotFileName | None
    last_snapshot_file_name: SnapshotFileName

    @property
    def is_first_ingestion(self) -> bool:
        """Check if this is the first ingestion (no prior processing).

        Returns True when the current snapshot to process is the same as
        the first snapshot, indicating no snapshots have been processed yet.

        Returns:
            True if current equals first, False otherwise.

        Example:
            >>> marker = SnapshotMarker("first.csv", "first.csv", "last.csv")
            >>> marker.is_first_ingestion
            True
            >>> marker = SnapshotMarker("first.csv", "second.csv", "last.csv")
            >>> marker.is_first_ingestion
            False
        """
        return self.current_snapshot_file_name == self.first_snapshot_file_name


class SnapshotRepository(ABC):
    """Abstract interface for snapshot storage access.

    Defines the contract for retrieving and navigating snapshots,
    regardless of underlying storage (filesystem, S3, database, etc.).

    Implementations must be stateless with respect to snapshot data —
    each method call should reflect the current state of storage.

    Example:
        >>> class MyRepository(SnapshotRepository):
        ...     def get_snapshots(self) -> Iterator[SnapshotEntry]:
        ...         yield SnapshotEntry(datetime.now(), "file.csv")
        ...     # ... implement other methods
    """

    @property
    @abstractmethod
    def directory(self) -> Path:
        """The base directory or location of the snapshots.

        Returns:
            The path or identifier of the snapshot storage location.
        """
        ...

    @abstractmethod
    def get_snapshots(self) -> Iterator[SnapshotEntry]:
        """Yield all snapshots without ordering guarantees.

        This is a generator that yields SnapshotEntry objects lazily,
        one at a time, without loading all files into memory.

        Yields:
            SnapshotEntry for each snapshot file found.
        """
        ...

    @abstractmethod
    def get_sorted_snapshots(self) -> list[SnapshotEntry]:
        """Return all snapshots sorted by timestamp ascending.

        Collects all snapshots into memory and sorts them chronologically.

        Returns:
            List of SnapshotEntry sorted by timestamp (oldest first).

        Raises:
            NoSnapshotsFoundError: If no snapshots exist.
        """
        ...

    @abstractmethod
    def read_marker(
        self,
        last_processed: datetime | None = None,
    ) -> SnapshotMarker:
        """Determine snapshot processing boundaries.

        Identifies the first, current (next to process), and last snapshot
        files for SCD Type 2 processing.

        Args:
            last_processed: Resume processing after this timestamp.
                If None, processing starts from the first snapshot.

        Returns:
            SnapshotMarker with first, current, and last snapshot filenames.
            current_snapshot_file_name is None if all snapshots have been processed.

        Raises:
            NoSnapshotsFoundError: If no snapshots exist.
        """
        ...


@dataclass(frozen=True, slots=True)
class GenericColumn[T]:
    name: str
    python_type: type[T]
    nullable: bool = False
    default_value: T | None = None
    extra_params: dict[str, object] | None = None

    def with_default(self, default_value: T) -> Self:
        """Create a GenericColumn with a specified default value.

        Args:
            default_value: The default value to set for the column.

        Returns:
            A new GenericColumn instance with the specified default value.

        Example:
            >>> col = GenericColumn(name="is_active", python_type=bool)
            >>> col_with_default = col.with_default(True)
            >>> col_with_default.default_value
            True
        """
        return replace(self, default_value=default_value)

    def to_type_tuple(self) -> tuple[str, type[T]]:
        """Get the column name and type as a tuple.

        Returns:
            A tuple of (column name, column type).

        Example:
            >>> col = GenericColumn(name="id", python_type=int)
            >>> col.to_type_tuple()
            ('id', int)
        """
        return (self.name, self.python_type)


@dataclass(frozen=True, slots=True)
class SCDColumns:
    """Metadata for SCD Type 2 columns in a table.

    Attributes:
        start_date: Column name for the start date of the record.
        end_date: Column name for the end date of the record.
        is_current: Column name indicating if the record is current.

    Example:
        >>> scd_cols = SCDColumns(
        ...     start_date="valid_from",
        ...     end_date="valid_to",
        ...     is_current="is_active",
        ...     is_deleted="is_deleted",
        ... )
        >>> scd_cols.is_current
        'is_active'
    """

    start_date: GenericColumn[datetime] = GenericColumn(
        name="valid_from",
        python_type=datetime,
        nullable=False,
        extra_params={"timezone": "UTC", "precision": "s"},
    )

    end_date: GenericColumn[datetime] = GenericColumn(
        name="valid_to",
        python_type=datetime,
        nullable=True,
        extra_params={"timezone": "UTC", "precision": "s"},
    )
    is_current: GenericColumn[bool] = GenericColumn(
        name="is_active", python_type=bool, nullable=False, default_value=False
    )
    is_deleted: GenericColumn[bool] = GenericColumn(
        name="is_deleted", python_type=bool, nullable=False, default_value=False
    )
    loaded_at: GenericColumn[datetime] = GenericColumn(
        name="loaded_at",
        python_type=datetime,
        nullable=False,
        default_value=datetime.now(tz=timezone.utc),
        # TODO: add validation for extra_params so that precision is one of
        # ns, us, ms, s, m, h, d, w, mo, q, y
        extra_params={"timezone": "UTC", "precision": "s"},
    )

    def to_typed_dict(self) -> dict[str, type]:
        """Get a dictionary mapping column names to their types.

        Returns:
            A dictionary where keys are SCD column names and values are their types.

        Example:
            >>> scd_cols = SCDColumns()
            >>> scd_cols.to_typed_dict()
            {
                'valid_from': str,
                'valid_to': str,
                'is_active': bool,
                'is_deleted': bool,
                'loaded_at': str
            }
        """
        return {
            c.name: c.python_type for c in (getattr(self, f.name) for f in fields(self))
        }

    def with_default_start_from(self, default_date: datetime) -> Self:
        """Create SCDColumns with a custom default for the start_date column.

        Args:
            default_date: The default datetime value for the start_date column.

        Returns:
            An SCDColumns instance with the specified default for start_date.

        Example:
            >>> from datetime import datetime
            >>> scd_cols = SCDColumns.with_default_start_from(datetime(9999, 12, 31))
            >>> scd_cols.start_date.default_value
            datetime.datetime(9999, 12, 31, 0, 0)
        """
        return self.__class__(
            start_date=self.start_date.with_default(default_date),
            is_current=replace(self.is_current),
            is_deleted=replace(self.is_deleted),
            loaded_at=replace(self.loaded_at),
            end_date=replace(self.end_date),
        )


class TargetTable(NamedTuple):
    """Metadata for a target table in SCD Type 2 processing.

    Attributes:
        name: The name of the target table.
        primary_keys: List of primary key column names.
        scd_columns: List of columns subject to SCD Type 2 tracking.

    Example:
        >>> table = TargetTable(
        ...     name="agent_tasks",
        ...     primary_keys=["agent_id", "task_id"],
        ...     scd_columns=["status", "assigned_at"],
        ... )
        >>> table.name
        'agent_tasks'
    """

    name: str
    primary_keys: list[str]
    scd_columns: SCDColumns = SCDColumns()
    # TODO replace with enum
    target_file_type: str = "delta"
