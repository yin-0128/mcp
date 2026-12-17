"""Shared by all mock servers: per-trial state, and a record of the mock's own crashes."""

from __future__ import annotations

import copy
from typing import Any


class MockState:
    """Mutable fake data for one trial, plus crashes the harness must not blame on the model."""

    def __init__(self, data: dict[str, Any]) -> None:
        self.data = copy.deepcopy(data)
        self.internal_errors: list[str] = []
