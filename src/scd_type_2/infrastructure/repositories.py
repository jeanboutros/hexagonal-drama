"""Filesystem-based snapshot repository implementation.

This module provides a concrete implementation of SnapshotRepository
that reads snapshot files from a local filesystem directory.
"""

from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from os import sep
from pathlib import Path
from string import Template

from scd_type_2.core.abc import (
    SnapshotEntry,
    SnapshotMarker,
    SnapshotRepository,
)
from scd_type_2.core.abc.abc import SnapshotFileName
from scd_type_2.core.exceptions import (
    InvalidSnapshotFilenameError,
    NoSnapshotsFoundError,
)


@dataclass(frozen=True, slots=True)
class FileSystemSnapshotRepository(SnapshotRepository):
    """Snapshot repository backed by filesystem CSV files.

    Reads snapshot files from a directory structure where each table
    has its own subdirectory containing timestamped CSV files.

    Attributes:
        _table_name: The table this repository manages.
        base_dir: Root directory for all snapshots.
        glob_pattern: Pattern to match snapshot files. Defaults to "*.csv".

    Example:
        >>> from pathlib import Path
        >>> repo = FileSystemSnapshotRepository(
        ...     _table_name="agent_tasks",
        ...     base_dir=Path("data"),
        ... )
        >>> marker = repo.read_marker()
        >>> for snapshot in repo.get_snapshots():
        ...     print(snapshot.filename)

    Directory structure expected::

        data/
        └── agent_tasks/
            ├── 20260115T080000__agent_tasks.csv
            ├── 20260115T140000__agent_tasks.csv
            └── 20260116T080000__agent_tasks.csv
    """

    table_name: str
    base_dir: Path
    # TODO replace with enum
    file_type: str = "csv"
    glob_pattern: str = "*.csv"
    separator: str = "__"

    @property
    def directory(self) -> Path:
        """The directory containing snapshots for this table.

        Returns:
            Path to the table's snapshot directory.

        Example:
            >>> repo = FileSystemSnapshotRepository("tasks", Path("data"))
            >>> repo.directory
            PosixPath('data/tasks')
        """
        return self.base_dir / self.table_name

    def _parse_timestamp(self, filename: str) -> datetime:
        """Extract timestamp from snapshot filename.

        Expected format: YYYYMMDDTHHmmss__tablename.csv
        The timestamp portion is before the first "__" delimiter.

        Args:
            filename: The snapshot filename to parse.

        Returns:
            Parsed datetime in UTC timezone.

        Raises:
            InvalidSnapshotFilenameError: If filename cannot be parsed.

        Example:
            >>> repo = FileSystemSnapshotRepository("t", Path("."))
            >>> repo._parse_timestamp("20260115T080000__tasks.csv")
            datetime.datetime(2026, 1, 15, 8, 0, tzinfo=datetime.timezone.utc)
        """
        parts = filename.split(self.separator)
        if len(parts) < 2:
            raise InvalidSnapshotFilenameError(
                filename, f"missing '{self.separator}' delimiter"
            )

        timestamp_str = parts[0]
        try:
            return datetime.fromisoformat(timestamp_str).replace(tzinfo=timezone.utc)
        except ValueError as e:
            raise InvalidSnapshotFilenameError(
                filename, f"invalid timestamp format: {e}"
            ) from e

    def get_snapshots(self) -> Iterator[SnapshotEntry]:
        """Yield snapshot entries lazily without sorting.

        Iterates through the table's snapshot directory and yields
        each matching file as a SnapshotEntry. Files are yielded
        in filesystem order (not sorted).

        Yields:
            SnapshotEntry for each snapshot file found.

        Raises:
            InvalidSnapshotFilenameError: If a file cannot be parsed.

        Example:
            >>> repo = FileSystemSnapshotRepository("tasks", Path("data"))
            >>> entries = list(repo.get_snapshots())
            >>> len(entries) > 0
            True
        """
        for path in self.directory.glob(self.glob_pattern):
            yield SnapshotEntry(
                timestamp=self._parse_timestamp(path.name),
                filename=path.name,
            )

    def get_sorted_snapshots(self) -> list[SnapshotEntry]:
        """Return snapshots sorted by timestamp ascending.

        Collects all snapshots into memory and sorts them chronologically
        from oldest to newest.

        Returns:
            List of SnapshotEntry sorted by timestamp (oldest first).

        Raises:
            NoSnapshotsFoundError: If no snapshots exist for the table.

        Example:
            >>> repo = FileSystemSnapshotRepository("tasks", Path("data"))
            >>> snapshots = repo.get_sorted_snapshots()
            >>> snapshots[0].timestamp < snapshots[-1].timestamp
            True
        """
        snapshots = list(self.get_snapshots())

        if not snapshots:
            raise NoSnapshotsFoundError(self.table_name)

        snapshots.sort(key=lambda entry: entry.timestamp)
        return snapshots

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
            current_snapshot_file_name is None if all snapshots have been
            processed.

        Raises:
            NoSnapshotsFoundError: If no snapshots exist for the table.

        Example:
            >>> repo = FileSystemSnapshotRepository("tasks", Path("data"))
            >>> marker = repo.read_marker()
            >>> marker.first_snapshot_file_name
            '20260115T080000__tasks.csv'
        """
        snapshots = self.get_sorted_snapshots()

        first_filename = snapshots[0].filename
        last_filename = snapshots[-1].filename

        if last_processed is None:
            current_filename = first_filename
        else:
            current_filename = next(
                (s.filename for s in snapshots if s.timestamp > last_processed),
                None,
            )

        return SnapshotMarker(
            first_snapshot_file_name=SnapshotFileName(
                file_name=first_filename,
                separator=self.separator,
                file_path=self.directory,
            ),
            current_snapshot_file_name=SnapshotFileName(
                file_name=current_filename,
                separator=self.separator,
                file_path=self.directory,
            )
            if current_filename
            else None,
            last_snapshot_file_name=SnapshotFileName(
                file_name=last_filename,
                separator=self.separator,
                file_path=self.directory,
            ),
        )
