from collections.abc import Callable
from pathlib import Path

import pytest

from capsa.assets import Asset, group
from capsa.scanner import scan


@pytest.fixture
def make(tmp_path: Path) -> Callable[[list[str]], list[Asset]]:
    """Empty files at the given paths under tmp_path, grouped into assets."""

    def made(names: list[str]) -> list[Asset]:
        for name in names:
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        return group(scan(tmp_path).files)

    return made
