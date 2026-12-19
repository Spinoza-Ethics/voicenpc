import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from bump_version import next_version  # noqa: E402


@pytest.mark.parametrize(
    "current, expected",
    [("1.0", "1.1"), ("1.8", "1.9"), ("1.9", "2.0"), ("2.9", "3.0"), ("9.9", "10.0")],
)
def test_minor_rolls_over_to_next_major_after_nine(current, expected):
    assert next_version(current) == expected


@pytest.mark.parametrize("bad", ["", "1", "1.0.0", "v1.0", "a.b", "1.x"])
def test_malformed_version_is_rejected(bad):
    with pytest.raises(ValueError):
        next_version(bad)
