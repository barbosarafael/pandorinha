"""Check literal file references in JSON configuration values."""

import argparse
import json
import re
import sys
from pathlib import Path


REFERENCE = re.compile(r"\{file:([^{}]+)\}")


def references(value):
    pending = [value]
    while pending:
        item = pending.pop()
        if isinstance(item, str):
            yield from REFERENCE.findall(item)
        elif isinstance(item, list):
            pending.extend(item)
        elif isinstance(item, dict):
            pending.extend(item.values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", nargs="?", type=Path, default=Path("opencode.json"))
    parser.add_argument("--quiet", action="store_true", help="suppress the success message")
    args = parser.parse_args()
    try:
        with args.config.open(encoding="utf-8") as stream:
            config = json.load(stream)
    except (OSError, UnicodeError, ValueError, RecursionError) as error:
        print(f"CONFIG_ERROR: {args.config}: {error}", file=sys.stderr)
        return 2

    missing = sorted({
        name for name in references(config)
        if "\0" in name or not (args.config.parent / name).is_file()
    })
    for name in missing:
        print(f"FILE_NOT_FOUND: {name!r}", file=sys.stderr)
    if missing:
        return 1
    if not args.quiet:
        print("OK: referências literais verificadas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
