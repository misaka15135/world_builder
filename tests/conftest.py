from pathlib import Path
from tempfile import TemporaryDirectory

import pytest


@pytest.fixture
def tmp_path():
    """Use a fresh private directory even with a shared Windows Temp root."""
    with TemporaryDirectory(prefix="wb-c2-") as path:
        yield Path(path)
