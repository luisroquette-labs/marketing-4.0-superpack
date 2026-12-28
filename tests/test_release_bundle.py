"""The release bundle must ship every engine at the commit pinned in the manifest."""
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MANIFEST = REPO_ROOT / "engines.lock.json"
WORKFLOW = REPO_ROOT / ".github/workflows/release-bundle.yml"
FETCH = REPO_ROOT / "scripts/fetch_engines.py"

EXPECTED_ENGINES = {
    "my-lp-makes-neil-proud",
    "my-utms-make-me-proud",
    "my-mailmkt-makes-neil-proud",
    "my-blog-makes-neil-proud",
    "my-dashboard-makes-me-proud",
    "claude-seo",
}


def git(repo, *args):
    identity = ("-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false")
    return subprocess.run(["git", "-C", str(repo), *identity, *args], check=True,
                          capture_output=True, text=True).stdout.strip()


def make_engine(tmp_path):
    repo = tmp_path / "remote/owner/engine.git"
    repo.mkdir(parents=True)
    git(repo, "init", "-q")
    commits = []
    for content in ("pinned", "newer"):
        (repo / "SKILL.md").write_text(content, encoding="utf-8")
        git(repo, "add", "SKILL.md")
        git(repo, "commit", "-q", "-m", content)
        commits.append(git(repo, "rev-parse", "HEAD"))
    return commits


def run_fetch(tmp_path, engine):
    manifest = tmp_path / "engines.lock.json"
    manifest.write_text(json.dumps({"engines": [engine]}), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(FETCH), str(manifest), str(tmp_path / "out"),
         "--base-url", (tmp_path / "remote").as_uri()],
        capture_output=True, text=True, timeout=60,
    )


def test_every_engine_has_a_fixed_commit():
    engines = json.loads(MANIFEST.read_text(encoding="utf-8"))["engines"]
    assert sorted(engine["name"] for engine in engines) == sorted(EXPECTED_ENGINES)
    for engine in engines:
        assert re.fullmatch(r"[0-9a-f]{40}", engine["commit"]), engine["name"]


def test_workflow_downloads_engines_only_through_the_manifest():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "run: python3 scripts/fetch_engines.py engines.lock.json marketing40\n" in workflow
    assert "git clone" not in workflow
    assert "github.com" not in workflow
    assert "continue-on-error" not in workflow


def test_workflow_checks_that_the_zip_carries_the_manifest():
    workflow = WORKFLOW.read_text(encoding="utf-8")
    assert "unzip -tq marketing-4.0-bundle.zip engines.lock.json" in workflow


def test_fetch_uses_the_pinned_commit_after_the_branch_moves(tmp_path):
    pinned, newer = make_engine(tmp_path)
    result = run_fetch(tmp_path, {"name": "engine", "repo": "owner/engine", "commit": pinned})
    assert result.returncode == 0, result.stderr
    assert pinned != newer
    assert (tmp_path / "out/engine/SKILL.md").read_text(encoding="utf-8") == "pinned"


def test_fetch_fails_when_the_commit_does_not_exist(tmp_path):
    make_engine(tmp_path)
    result = run_fetch(tmp_path, {"name": "engine", "repo": "owner/engine", "commit": "0" * 40})
    assert result.returncode != 0
    assert "could not download commit" in result.stderr


def test_fetch_rejects_an_engine_without_a_fixed_commit(tmp_path):
    make_engine(tmp_path)
    for commit in ("main", "", "abc1234"):
        result = run_fetch(tmp_path, {"name": "engine", "repo": "owner/engine", "commit": commit})
        assert result.returncode != 0
        assert "40-character commit" in result.stderr
    assert not (tmp_path / "out").exists()
