"""A use case and the conditions required to run it in a workspace."""

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Operation:
    # New mutations require an idle workspace and an editor unless declared otherwise.
    handler: Callable
    editor: bool = True
    interactive: bool = False
    refresh: bool = False
