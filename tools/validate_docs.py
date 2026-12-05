#!/usr/bin/env python3
"""Validate project-owned documentation without scanning installed third-party packages."""

import json
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit


def validate(root):
    errors = []
    project = json.loads((root / "project.json").read_text())
    required = [
        "README.md",
        "LICENSE",
        "AGENTS.md",
        "CONTRIBUTING.md",
        "SECURITY.md",
        "docs/PROJECT_PLAN.md",
        "docs/ROADMAP.md",
        "docs/CONTRACTS.md",
    ]
    for name in required:
        if not (root / name).is_file():
            errors.append("Missing " + name)
    if project["implementation_status"] not in {"NOT_STARTED", "IN_PROGRESS"}:
        errors.append("Unknown implementation state")
    if "arthaventure" in project["repository_name"].lower():
        errors.append("Standalone repository must have a neutral name")
    for file in root.rglob("*.md"):
        if any(part.startswith(".") for part in file.relative_to(root).parts) or any(
            part in {"dist", "build", "htmlcov"} for part in file.relative_to(root).parts
        ):
            continue
        text = file.read_text()
        if not text.endswith("\n") or any(line != line.rstrip() for line in text.splitlines()):
            errors.append(str(file.relative_to(root)) + ": whitespace/newline")
        for target in re.findall(r"\[[^\]]*\]\(([^\s)]+)\)", text):
            if urlsplit(target).scheme or target.startswith("#"):
                continue
            resolved = (file.parent / unquote(target.split("#")[0])).resolve()
            if not resolved.is_relative_to(root.resolve()) or not resolved.exists():
                errors.append(str(file.relative_to(root)) + ": broken local link " + target)
    return errors


if __name__ == "__main__":
    issues = validate(Path(__file__).resolve().parents[1])
    print(json.dumps({"status": "FAIL" if issues else "PASS", "errors": issues}, indent=2))
    raise SystemExit(bool(issues))
