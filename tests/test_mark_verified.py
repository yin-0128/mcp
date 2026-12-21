import importlib.util
import shutil
import subprocess
import sys
from pathlib import Path

from workbench.tasks import load_tasks

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "mark_verified.py"


def test_marks_a_copy_and_changes_only_the_verification_fields(tmp_path):
    spec = importlib.util.spec_from_file_location("mark_verified", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    shutil.copytree(ROOT / "tasks" / "dev", tmp_path / "dev")
    fields = {"verified", "verified_by", "verified_on"}
    checked = 0
    module.mark(tmp_path / "dev", "someone", "2026-12-22")
    for pair in ("slack-teams", "github-jira", "obsidian-filesystem"):
        before = load_tasks(ROOT / "tasks" / "dev" / pair, allow_unverified=True)
        after = load_tasks(tmp_path / "dev" / pair)  # refuses anything unverified
        checked += len(after)
        for a, b in zip(before, after, strict=True):
            assert a.model_dump(exclude=fields) == b.model_dump(exclude=fields)
    assert checked == 40
    assert module.mark(tmp_path / "dev", "someone else", "2027-01-01") == 0


def test_refuses_without_a_person_at_a_terminal():
    r = subprocess.run([sys.executable, str(SCRIPT)], input="yes\n", capture_output=True, text=True)
    assert r.returncode == 2 and "Refused" in r.stdout
