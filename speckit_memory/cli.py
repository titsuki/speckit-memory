"""Small dependency-free CLI, deliberately emitting no raw source on failures."""

import argparse
import json
import sys
from pathlib import Path

from .core import MemoryError, commit, config, discover, generate, prepare, read_memory
from .privacy import Privacy


def main(argv=None):
    parser = argparse.ArgumentParser(prog="speckit-memory")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="Project root (default: current directory)")
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("prepare", help="Collect sanitized evidence and discover document plugins")
    sub.add_parser("plugins", help="Validate and list all discovered document providers")
    generator = sub.add_parser("generate", help="Run plugin-owned generators against prepared sanitized evidence")
    generator.add_argument("--run", required=True)
    reader = sub.add_parser("read", help="Read sanitized memory as development context without writing files")
    reader.add_argument("--document", action="append", help="Include this optional target (repeatable); spec.md and plan.md are always included")
    save = sub.add_parser("commit", help="Validate drafts and update managed memory regions")
    save.add_argument("--run", required=True)
    save.add_argument("--check", action="store_true", help="Validate and report changes without writing memory")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    try:
        if not root.is_dir():
            raise MemoryError("Project root must be an existing directory")
        if args.action == "prepare":
            result = prepare(root)
        elif args.action == "commit":
            result = commit(root, args.run, args.check)
        elif args.action == "generate":
            result = generate(root, args.run)
        elif args.action == "read":
            result = read_memory(root, args.document)
        else:
            privacy = Privacy(config(root)["redact_literals"])
            targets, _ = discover(root, privacy)
            result = {"schema_version": "1.0", "documents": targets}
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except MemoryError as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    except (OSError, UnicodeError, ValueError, TypeError, KeyError):
        print('{"error": "Unable to read or write synchronization data; inspect local files and permissions"}', file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
