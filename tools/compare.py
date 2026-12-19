"""Run the bundled examples and print a small decision table."""

import argparse
import json

from verify import ROOT, run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    folders = sorted(p for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").is_file())
    kinds = ("demo", "ready", "other")
    parser.add_argument("skill", nargs="?", choices=[p.name for p in folders])
    parser.add_argument("example", nargs="?", choices=kinds)
    args = parser.parse_args()
    if args.example:
        result = run(ROOT / "skills" / args.skill, args.example)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return
    print(f"{'Skill':16} {'demo':22} {'ready':12} other")
    for folder in folders:
        if args.skill and args.skill != folder.name:
            continue
        a, b, c = (run(folder, kind)["decision"] for kind in kinds)
        print(f"{folder.name:16} {a:22} {b:12} {c}")


if __name__ == "__main__":
    main()
