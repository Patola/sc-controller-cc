# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Check every action in a corpus of profiles and menus against the signatures.

	python3 -m sccprofile.check_corpus default_profiles profile_examples

This tests the signatures as much as the profiles: they come from documents,
and real profiles show where a document is wrong or silent. Read-only. Exits 1
if any action is invalid, any file could not be read, or nothing was found.

Clean-room: written from the documents in `docs/`, with no reference to the
implementation in `scc_cc`.
"""

import argparse
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .check import Problem, ProblemLevel, check_action
from .errors import ProfileError
from .jsonio import read_text
from .nodes import Call, Opaque
from .parser import parse_action
from .roundtrip import find_files, raw_actions


@dataclass
class Report:
	"""What a run found."""

	files: int = 0
	unreadable: list[Path] = field(default_factory=list)
	actions: int = 0
	#: Actions containing text the library could not read. What it could read
	#: around that text is still checked.
	opaque: int = 0
	#: Actions by the most serious problem in each. The rest have none.
	worst: Counter[ProblemLevel] = field(default_factory=Counter)
	#: How often each keyword was checked.
	calls: Counter[str] = field(default_factory=Counter)
	#: Every problem, with the file and the action it was found in.
	problems: list[tuple[Path, str, Problem]] = field(default_factory=list)

	def grouped(self, level: ProblemLevel) -> dict[tuple[str, str], list[tuple[Path, str]]]:
		"""The problems at one level, by keyword and message, commonest first.

		A remark in brackets at the end of a message is left out, so that using
		a number for a name is one finding and not one for every key.
		"""
		groups = defaultdict(list)
		for path, text, problem in self.problems:
			if problem.level is level:
				keyword = problem.node.keyword if isinstance(problem.node, Call) else "-"
				groups[keyword, problem.message.split(" (")[0]].append((path, text))
		return dict(sorted(groups.items(), key=lambda item: -len(item[1])))


def run(paths: list[Path]) -> Report:
	"""Check every action in the profiles and menus under `paths`."""
	report = Report()
	for path in find_files(paths):
		report.files += 1
		try:
			texts = list(raw_actions(json.loads(read_text(path))))
		except (ProfileError, json.JSONDecodeError):
			report.unreadable.append(path)
			continue
		for text in texts:
			tree = parse_action(text)
			problems = check_action(tree)
			nodes = list(tree.walk())
			report.actions += 1
			report.opaque += any(isinstance(n, Opaque) for n in nodes)
			report.calls.update(n.keyword for n in nodes if isinstance(n, Call))
			report.problems += [(path, text, p) for p in problems]
			for level in ProblemLevel:
				if any(p.level is level for p in problems):
					report.worst[level] += 1
					break
	return report


def main(argv: list[str] | None = None) -> int:
	"""Command line entry point."""
	ap = argparse.ArgumentParser(
		prog="python3 -m sccprofile.check_corpus", description=(__doc__ or "").split("\n")[0],
	)
	ap.add_argument("paths", nargs="+", type=Path, help="files, or directories to search")
	ap.add_argument("--show", type=int, default=0, metavar="N", help="actions to quote for each finding (default 0)")
	args = ap.parse_args(argv)
	r = run(args.paths)
	clean = r.actions - sum(r.worst.values())
	print(f"{r.files} files, {len(r.unreadable)} unreadable")
	print(f"{r.actions} actions, {r.opaque} containing text that could not be read")
	print(f"{sum(r.calls.values())} calls to {len(r.calls)} keywords")
	print(f"  {clean:>6} actions as documented")
	for level in reversed(list(ProblemLevel)):
		print(f"  {r.worst[level]:>6} actions {level.value}")
	for level in ProblemLevel:
		for (keyword, message), places in r.grouped(level).items():
			files = len({path for path, _ in places})
			print(f"\n{level.value}: {keyword}: {message}\n  {len(places)} times in {files} files")
			for path, text in places[: args.show]:
				print(f"    {path.name}: {text}")
	return 1 if r.worst[ProblemLevel.INVALID] or r.unreadable or not r.files else 0


if __name__ == "__main__":
	sys.exit(main())
