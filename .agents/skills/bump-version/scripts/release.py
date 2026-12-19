"""Keep Spec Kit Memory versions and changelog in sync. Run from the repository root."""

import argparse
from pathlib import Path
import re
import subprocess

MANIFEST = Path("extension.yml")
CHANGELOG = Path("CHANGELOG.md")
TREE = "https://github.com/titsuki/speckit-memory/tree/"
GROUPS = ("Improvements", "Removals", "Additions", "Fixes")
NUMBER = r"(?:0|[1-9][0-9]*)"
VERSION = rf"{NUMBER}\.{NUMBER}\.{NUMBER}"
# Restrict edits to the release fields, leaving tool and dependency versions alone.
FIELDS = {
    MANIFEST: re.compile(rf'^extension:\n(?: .+\n)*?  version: "({VERSION})"$', re.M),
    Path("pyproject.toml"): re.compile(rf'^\[project\]\n(?:[^\[\n].*\n|\n)*?version = "({VERSION})"$', re.M),
    Path("speckit_memory/__init__.py"): re.compile(rf'^__version__ = "({VERSION})"$', re.M),
}


def number(version):
    if not re.fullmatch(VERSION, version):
        raise ValueError(f"Expected X.Y.Z, got {version!r}.")
    return tuple(map(int, version.split(".")))


def read_versions():
    fields = {}
    for path, pattern in FIELDS.items():
        match = pattern.search(path.read_text(encoding="utf-8"))
        if not match:
            raise ValueError(f'Expected a release version in the form "X.Y.Z" in {path}.')
        fields[path] = match
    version = fields[MANIFEST][1]
    for path, match in fields.items():
        if match[1] != version:
            raise ValueError(f"{path} has {match[1]}, expected {version} from {MANIFEST}.")
    return fields


def read_entry(version, changelog):
    entries = re.split(r"(?=^# New in )", changelog, flags=re.M)
    entries = [entry.strip() for entry in entries if entry.strip()]
    if not entries or entries[0].splitlines()[0] != f"# New in {version}:":
        raise ValueError(f"CHANGELOG.md must start with # New in {version}:")
    previous = None
    for entry in entries:
        title, _, body = entry.partition("\n")
        current = title.removeprefix("# New in ").removesuffix(":")
        if previous and number(current) >= number(previous):
            raise ValueError("List each version once, newest first.")
        if not body.endswith("\n" + TREE + current):
            raise ValueError(f"Expected the tree URL for {current}.")
        previous = current
    notes = entries[0].split("\n", 1)[1].rsplit("\n", 1)[0].strip()
    if notes.startswith("+ "):
        if re.findall(r"^\+ (.+):$", notes, re.M) != list(GROUPS):
            raise ValueError("Expected changelog groups in order: " + ", ".join(GROUPS))
        if not re.search(r"^    \+ (?!None\.$).+", notes, re.M):
            raise ValueError("Write the release notes in CHANGELOG.md before continuing.")
    elif not notes:
        raise ValueError("Write the release notes in CHANGELOG.md before continuing.")
    return notes


def git(*args):
    return subprocess.check_output(["git", *args], text=True).strip()


def prepare(fields, changelog, current, target):
    number(target)
    if git("branch", "--show-current") != f"bump-{target}":
        raise ValueError(f"Switch to bump-{target} before preparing the release.")
    tags = {tag for tag in git("tag", "--list").splitlines() if re.fullmatch(VERSION, tag)}
    if target in tags or number(target) < number(current):
        raise ValueError(f"Version {target} is already tagged or older than {current}.")
    if tags:
        if current not in tags or number(target) <= max(map(number, tags)):
            raise ValueError("Check the current release tag and choose a higher version.")
        groups = "\n".join(f"+ {group}:\n    + None." for group in GROUPS)
        updated = f"# New in {target}:\n\n{groups}\n\n{TREE}{target}\n\n{changelog}"
    else:
        # The first entry is a draft until its tag exists.
        if changelog.count("# New in ") != 1 or git("rev-parse", "--is-shallow-repository") == "true":
            raise ValueError("Fetch the full release history and tags before preparing a release.")
        updated = changelog.replace(f"# New in {current}:", f"# New in {target}:", 1)
        updated = updated.replace(TREE + current, TREE + target, 1)
    for path, match in fields.items():
        start, end = match.span(1)
        path.write_text(match.string[:start] + target + match.string[end:], encoding="utf-8")
    CHANGELOG.write_text(updated, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check", "prepare", "notes"))
    parser.add_argument("version", nargs="?")
    args = parser.parse_args()
    try:
        fields = read_versions()
        current = fields[MANIFEST][1]
        changelog = CHANGELOG.read_text(encoding="utf-8")
        notes = read_entry(current, changelog)
        if args.action == "prepare":
            if not args.version:
                parser.error("prepare requires a target version")
            prepare(fields, changelog, current, args.version)
            print(f"Prepared {args.version}. Review and complete CHANGELOG.md.")
        elif args.version is not None and args.version != current:
            parser.error(f"Expected {args.version}, found {current}.")
        else:
            print(notes if args.action == "notes" else current)
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
