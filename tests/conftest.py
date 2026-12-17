from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DEV_TASKS = ROOT / "tasks" / "dev"


@pytest.fixture
def anyio_backend():
    return "asyncio"
