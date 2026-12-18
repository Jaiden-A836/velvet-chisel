"""What Velvet Chisel does and how it reports.

The job is "Batch Renamer" (Normalize file names with an optional prefix) and results are handled by
"Dry-Run Guard" (Preview actions before applying). Nothing on disk changes unless
`Options.apply` is set.
"""

import json
import shutil
import time
from pathlib import Path

NOTES_LIMIT = 7
NAME_MAX = 55
POLL_TICKS = 2


class Action:
    """One planned or reported step: a move, a rename or a note."""

    def __init__(self, kind, source=None, target=None, text=""):
        self.kind, self.source, self.target, self.text = kind, source, target, text


class Options:
    """Settings of one run."""

    def __init__(self, apply=False, prefix=""):
        self.apply = apply
        self.prefix = prefix


class Report:
    """What a run found and did."""

    def __init__(self):
        self.scanned = 0
        self.actions = []
        self.counts = {}
        self.applied = 0
        self.changes = []

    def count(self, key, amount=1):
        """Add to a named counter."""
        self.counts[key] = self.counts.get(key, 0) + amount


def files_in(root):
    """Regular, non-hidden files directly inside `root`, sorted by name."""
    return sorted(p for p in Path(root).iterdir() if p.is_file() and not p.name.startswith("."))


def format_action(action):
    """One line of text for an action."""
    if action.kind == "note":
        return action.text
    if action.kind == "move":
        return f"move {action.source.name} -> {action.target.parent.name}/{action.target.name}"
    return f"rename {action.source.name} -> {action.target.name}"


def apply_actions(report):
    """Carry out every move and rename, never overwriting an existing file."""
    for action in report.actions:
        if action.kind == "note" or action.target.exists():
            continue
        action.target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(action.source), str(action.target))
        report.applied += 1


TASK = "give files clean, predictable names"


def normalize(text):
    """Lowercase letters and digits separated by single dashes."""
    out = ""
    for char in text:
        if char.isalnum():
            out += char.lower()
        elif out and not out.endswith("-"):
            out += "-"
    return out.rstrip("-")


def clean_name(path, prefix):
    name = normalize(path.stem)[:NAME_MAX] or "file"
    if prefix and not name.startswith(prefix):
        name = prefix + name
    return name + path.suffix.lower()


def analyze(root, options):
    """Plan a rename for every file whose name is not already clean, never reusing
    a name that exists or is already planned."""
    report = Report()
    text = normalize(options.prefix)
    prefix = text + "-" if text else ""
    files = files_in(root)
    used = {path.name.lower() for path in files}
    for path in files:
        report.scanned += 1
        wanted = clean_name(path, prefix)
        if wanted == path.name:
            report.count("unchanged")
            continue
        used.discard(path.name.lower())
        candidate, suffix = wanted, 2
        stem, dot, extension = wanted.rpartition(".")
        while candidate.lower() in used:
            candidate = f"{stem}-{suffix}.{extension}" if dot else f"{wanted}-{suffix}"
            suffix += 1
        used.add(candidate.lower())
        report.count("renamed")
        report.actions.append(Action("rename", path, path.with_name(candidate)))
    return report



MODE = "preview first: nothing changes until --apply is given"


def execute(root, report, options):
    if options.apply:
        apply_actions(report)


def render(report):
    """A readable summary: counters, then every step, then what happened."""
    lines = [f"scanned {report.scanned} file(s)"]
    lines += [f"  {key}: {value}" for key, value in report.counts.items()]
    lines += [f"  {format_action(action)}" for action in report.actions]
    if report.applied:
        lines.append(f"applied {report.applied} change(s)")
    else:
        lines.append("preview only; run again with --apply to make the changes")
    return "\n".join(lines) + "\n"



def run(root, options):
    """Analyze `root`, execute the pipeline and return the finished report."""
    root = Path(root).expanduser()
    if not root.is_dir():
        raise NotADirectoryError(f"{root} is not a folder")
    report = analyze(root, options)
    execute(root, report, options)
    return report


def create_demo(parent):
    """Make a small folder with messy files to try the tool on."""
    folder = Path(parent) / "velvet-chisel-demo"
    folder.mkdir(parents=True, exist_ok=True)
    samples = {
        "Holiday Photo 1.PNG": "image",
        "Report FINAL (v2).docx": "document",
        "notes.txt": "2024-01-01 ERROR disk full\n2024-01-01 WARN slow\nok\n",
        "main.py": "print('hi')\n",
        "backup.zip": "zip",
        "server.log": "ERROR boot failed\nWARN retry\n",
    }
    for name, content in samples.items():
        (folder / name).write_text(content, encoding="utf-8")
    return folder
