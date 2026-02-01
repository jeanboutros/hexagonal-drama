"""Custom exception hierarchy for the SCD Type 2 system.

All custom exceptions inherit from SCDError to allow catching
all domain-specific errors with a single except clause.
"""


class SCDError(Exception):
    """Base exception for all SCD Type 2 errors."""


class NoSnapshotsFoundError(SCDError):
    """Raised when no snapshot files exist for a table.

    Attributes:
        table_name: The table that was searched.

    Example:
        >>> raise NoSnapshotsFoundError("agent_tasks")
        Traceback (most recent call last):
            ...
        NoSnapshotsFoundError: No snapshots found for table 'agent_tasks'
    """

    def __init__(self, table_name: str) -> None:
        self.table_name = table_name
        super().__init__(f"No snapshots found for table '{table_name}'")


class InvalidSnapshotFilenameError(SCDError):
    """Raised when a snapshot filename cannot be parsed.

    Attributes:
        filename: The invalid filename.
        reason: Why parsing failed.

    Example:
        >>> raise InvalidSnapshotFilenameError("bad_file.csv", "missing timestamp")
        Traceback (most recent call last):
            ...
        InvalidSnapshotFilenameError: Invalid snapshot filename 'bad_file.csv': missing timestamp
    """

    def __init__(self, filename: str, reason: str) -> None:
        self.filename = filename
        self.reason = reason
        super().__init__(f"Invalid snapshot filename '{filename}': {reason}")
