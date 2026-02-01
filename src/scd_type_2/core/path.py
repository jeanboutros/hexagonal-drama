from pathlib import Path

from scd_type_2.core import _get_project_root


def get_snapshots_dir() -> Path:
    """Return the root directory where snapshots are stored.

    This is generally a function that should retrieve the path
    from a configuration file.

    Returns:
        Path to the snapshots root directory.
    """
    return _get_project_root() / "data"


def get_versioned_data_dir() -> Path:
    """Return the root directory where versioned data is stored.

    This is generally a function that should retrieve the path
    from a configuration file.

    Returns:
        Path to the versioned data root directory.
    """
    return _get_project_root() / "data" / "versioned_data"
