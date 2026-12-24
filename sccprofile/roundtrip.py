# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Round-trip a corpus of profiles and menus and report how faithful it was.

	python3 -m sccprofile.roundtrip default_profiles profile_examples

Read-only: nothing is ever written to the corpus. Exits 1 if any action
changed meaning, any file lost data, or an untouched action or file value came
back different. Not parsing, and being respelled by the canonical writer, are
reported but are not failures: both are allowed by the specification.

Clean-room: written from the specifications in `docs/`, with no reference to
the implementation in `scc_cc` nor to `tools/profile_roundtrip.py`.
"""

import argparse
import json
import sys
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .binding import Binding
from .errors import ProfileError
from .jsonio import read_text
from .menu import dumps_menu, loads_menu
from .nodes import Opaque
from .parser import parse_action
from .profile import Profile
from .writer import to_string

SUFFIXES = (".sccprofile", ".menu")


@dataclass
class Report:
	"""What a run found. Lists hold (file, detail) pairs."""

	files: int = 0
	unreadable: list[tuple[Path, str]] = field(default_factory=list)
	actions: int = 0
	opaque: list[tuple[Path, str]] = field(default_factory=list)
	changed: list[tuple[Path, str]] = field(default_factory=list)
	respelled: list[tuple[Path, str]] = field(default_factory=list)
	not_preserved: list[tuple[Path, str]] = field(default_factory=list)
	data_lost: list[tuple[Path, str]] = field(default_factory=list)
	files_identical: int = 0

	@property
	def ok(self) -> bool:
		"""Whether nothing was lost or altered."""
		return not (self.changed or self.not_preserved or self.data_lost)


def find_files(paths: list[Path], include_mod: bool = False) -> list[Path]:
	"""Every profile and menu under `paths`, hidden ones included."""
	suffixes = SUFFIXES + ((".mod",) if include_mod else ())
	out: list[Path] = []
	for path in paths:
		if path.is_dir():
			out.extend(p for p in sorted(path.rglob("*")) if p.is_file() and p.name.endswith(suffixes))
		else:
			out.append(path)
	return out


def raw_actions(obj: Any) -> Iterator[str]:
	"""Every `action` string in decoded JSON, found without the library's help."""
	if isinstance(obj, dict):
		for key, value in obj.items():
			if key == "action" and isinstance(value, str):
				yield value
			else:
				yield from raw_actions(value)
	elif isinstance(obj, list):
		for value in obj:
			yield from raw_actions(value)


def check_action(text: str, path: Path, report: Report) -> None:
	"""Round-trip one action string."""
	report.actions += 1
	tree = parse_action(text)
	if any(isinstance(n, Opaque) for n in tree.walk()):
		report.opaque.append((path, text))
	canonical = to_string(tree)
	if parse_action(canonical) != tree:
		report.changed.append((path, f"{text}  ->  {canonical}"))
	if canonical != text:
		report.respelled.append((path, f"{text}  ->  {canonical}"))
	if Binding.from_json({"action": text}).to_json() != {"action": text}:
		report.not_preserved.append((path, text))


def check_file(path: Path, report: Report) -> None:
	"""Round-trip one file, and every action in it."""
	report.files += 1
	try:
		raw = read_text(path)
		obj = json.loads(raw)
		# Decided by content: a menu is a list and a profile is an object.
		out = dumps_menu(loads_menu(raw)) if isinstance(obj, list) else Profile.loads(raw).dumps()
	except (ProfileError, json.JSONDecodeError) as exc:
		report.unreadable.append((path, str(exc)))
		return
	for text in raw_actions(obj):
		check_action(text, path, report)
	# Compared as sorted text: Python calls 1, 1.0 and True equal.
	if json.dumps(json.loads(out), sort_keys=True) != json.dumps(obj, sort_keys=True):
		report.data_lost.append((path, "saved file does not hold the same data"))
	if not isinstance(obj, list):
		seen, there = sorted(Profile.loads(raw).action_texts()), sorted(raw_actions(obj))
		if seen != there:
			report.data_lost.append((path, f"library found {len(seen)} actions of {len(there)}"))
	report.files_identical += out == raw


def run(paths: list[Path], include_mod: bool = False) -> Report:
	"""Round-trip everything under `paths`."""
	report = Report()
	for path in find_files(paths, include_mod):
		check_file(path, report)
	return report


def main(argv: list[str] | None = None) -> int:
	"""Command line entry point."""
	ap = argparse.ArgumentParser(prog="python3 -m sccprofile.roundtrip", description=(__doc__ or "").split("\n")[0])
	ap.add_argument("paths", nargs="+", type=Path, help="files, or directories to search")
	ap.add_argument("--include-mod", action="store_true", help="also read *.mod files")
	ap.add_argument("--show", type=int, default=5, metavar="N", help="examples to list of each finding (default 5)")
	args = ap.parse_args(argv)
	r = run(args.paths, args.include_mod)

	def line(label: str, count: int, total: int) -> None:
		print(f"  {label:<44}{count:>6} / {total}  ({100 * count / total if total else 0:.2f}%)")

	readable = r.files - len(r.unreadable)
	print("Action strings")
	line("parse completely", r.actions - len(r.opaque), r.actions)
	line("same tree after write and read", r.actions - len(r.changed), r.actions)
	line("byte-identical, rebuilt from the tree", r.actions - len(r.respelled), r.actions)
	line("byte-identical, saved without editing", r.actions - len(r.not_preserved), r.actions)
	print("Files")
	line("readable", readable, r.files)
	line("same data after load and save", readable - len({p for p, _ in r.data_lost}), readable)
	line("byte-identical after load and save", r.files_identical, readable)
	for title, found in (
		("Unreadable files", r.unreadable),
		("Kept as opaque text", r.opaque),
		("CHANGED MEANING", r.changed),
		("NOT PRESERVED", r.not_preserved),
		("DATA LOST", r.data_lost),
		("Respelled when rebuilt", r.respelled),
	):
		if found:
			print(f"\n{title}: {len(found)}")
			for path, detail in found[: args.show]:
				print(f"  {path.name}: {detail}")
	return 0 if r.ok and r.files else 1


if __name__ == "__main__":
	sys.exit(main())
