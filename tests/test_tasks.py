import json

import pytest
from conftest import DEV_TASKS

from workbench.tasks import Task, UnverifiedTasks, load_tasks


def test_unverified_tasks_are_refused_by_default():
    with pytest.raises(UnverifiedTasks, match="--allow-unverified"):
        load_tasks(DEV_TASKS)


def test_sample_tasks_load_and_are_all_unverified():
    tasks = load_tasks(DEV_TASKS, allow_unverified=True)
    assert len(tasks) == 3
    assert {t.kind for t in tasks} == {"one_tool", "multi_step", "no_tool"}
    # Only a human may verify. If this fails, someone set verified without review.
    assert not any(t.verified for t in tasks)


def test_verified_needs_a_name_and_date(tmp_path):
    raw = json.loads((DEV_TASKS / "issues-notool-01.json").read_text(encoding="utf-8"))
    raw["verified"] = True
    with pytest.raises(ValueError, match="verified_by"):
        Task.model_validate(raw)


def test_duplicate_ids_are_refused(tmp_path):
    src = (DEV_TASKS / "issues-notool-01.json").read_text(encoding="utf-8")
    (tmp_path / "a.json").write_text(src, encoding="utf-8")
    (tmp_path / "b.json").write_text(src, encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate"):
        load_tasks(tmp_path, allow_unverified=True)
