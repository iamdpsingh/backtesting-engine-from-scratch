#!/usr/bin/env python3
"""Validate this planned standalone project's documentation; no runtime is claimed."""

import json
from pathlib import Path
import re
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
    if project["implementation_status"] != "NOT_STARTED":
        errors.append("Update this planning-only validator when implementing runtime")
    if "arthaventure" in project["repository_name"].lower():
        errors.append("Standalone repository must have a neutral name")
    for file in root.rglob("*.md"):
        if ".git" in file.parts:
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
