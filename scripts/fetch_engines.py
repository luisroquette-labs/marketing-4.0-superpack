"""Download every bundle engine at the exact commit recorded in the manifest."""
import argparse
import json
import re
import subprocess
from pathlib import Path


def load_engines(manifest):
    engines = json.loads(Path(manifest).read_text(encoding="utf-8"))["engines"]
    if not engines:
        raise SystemExit(f"{manifest}: no engines listed")
    seen = set()
    for engine in engines:
        name = engine.get("name", "")
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name) or name in seen:
            raise SystemExit(f"{manifest}: invalid or repeated engine name {name!r}")
        seen.add(name)
        if not re.fullmatch(r"[\w-]+/[\w.-]+", engine.get("repo", "")):
            raise SystemExit(f"{manifest}: {name} needs a repo in owner/name form")
        if not re.fullmatch(r"[0-9a-f]{40}", engine.get("commit", "")):
            raise SystemExit(f"{manifest}: {name} needs a full 40-character commit")
    return engines


def git(target, *args):
    return subprocess.run(["git", "-C", str(target), *args], check=True,
                          stdout=subprocess.PIPE, text=True).stdout.strip()


def fetch(engine, dest, base_url):
    target = Path(dest) / engine["name"]
    target.mkdir(parents=True)
    git(target, "init", "-q")
    git(target, "fetch", "-q", "--depth", "1", f"{base_url}/{engine['repo']}.git", engine["commit"])
    git(target, "checkout", "-q", "--detach", "FETCH_HEAD")
    if git(target, "rev-parse", "HEAD") != engine["commit"]:
        raise SystemExit(f"{engine['name']}: downloaded commit differs from the manifest")
    print(f"{engine['name']} {engine['commit']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("dest")
    parser.add_argument("--base-url", default="https://github.com")
    args = parser.parse_args()
    for engine in load_engines(args.manifest):
        try:
            fetch(engine, args.dest, args.base_url)
        except subprocess.CalledProcessError as error:
            raise SystemExit(f"{engine['name']}: could not download commit {engine['commit']}") from error


if __name__ == "__main__":
    main()
