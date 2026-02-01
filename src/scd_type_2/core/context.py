from pathlib import Path
from dataclasses import dataclass, field
import logging
from scd_type_2.core import get_main_logger


def _get_project_root() -> Path:
    """Determine the project root directory.

    The project root is identified by traversing up from this file's location
    until we find a directory containing pyproject.toml.

    :returns: Absolute path to the project root.
    :raises FileNotFoundError: If project root cannot be determined.

    Example:
        Get project root::

            root = _get_project_root()
            config_path = root / "config" / "config.yaml"
    """
    current = Path(__file__).resolve()

    # Traverse up looking for pyproject.toml
    for parent in current.parents:
        if (parent / "pyproject.toml").exists():
            return parent

    # Fallback: assume 4 levels up from this file
    # src/agent_feng/core/context.py -> project root
    fallback = Path(__file__).resolve().parent.parent.parent.parent

    if fallback.exists():
        return fallback

    msg = "Could not determine project root directory"
    raise FileNotFoundError(msg)


def _get_config_path() -> Path:
    """Get the path to the configuration file.

    Assumes config.yaml is located in the project root directory.

    :returns: Path to config.yaml
    """
    # TODO: This should be read from the an environment variable or CLI argument
    return _get_project_root() / "config" / "config.yaml"


@dataclass(frozen=True, slots=True)
class ProjectContext:
    """Contextual information about the SCD Type 2 project.

    Attributes:
        project_root: The root directory of the project.
        config_path: Path to the configuration file.

    Example:
        >>> context = ProjectContext(
        ...     project_root=Path("/path/to/project"),
        ...     config_path=Path("/path/to/project/config.yaml"),
        ... )
        >>> context.project_root
        PosixPath('/path/to/project')
    """

    project_root: Path = field(default_factory=_get_project_root)
    config_path: Path = field(default_factory=_get_config_path)
    main_logger: logging.Logger = field(
        default_factory=get_main_logger, hash=False, compare=False, repr=False
    )
