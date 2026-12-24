# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Regenerate `_input_codes.py` from the kernel's list of input event codes.

	python3 -m sccprofile.generate_input_codes           # rewrite the table
	python3 -m sccprofile.generate_input_codes --check   # only compare

The table is committed, so the library needs no kernel headers. Run this again
to pick up names a newer kernel added.

Only names and numbers are taken from the header, which is the public interface
that defines them. Its comments, layout and wording are not copied.

Clean-room: written from the header's own format, with no reference to the
implementation in `scc_cc`.
"""

import argparse
import re
import sys
from pathlib import Path

HEADER = Path("/usr/include/linux/input-event-codes.h")
OUTPUT = Path(__file__).with_name("_input_codes.py")

#: The table each prefix goes in.
TABLES = {"KEY": "KEYS", "BTN": "KEYS", "ABS": "AXES", "REL": "RELS"}

#: Definitions that describe the numbering rather than name an input. Spelled
#: out because a pattern such as `*_MAX` would also drop KEY_BRIGHTNESS_MAX.
NOT_INPUTS = frozenset({
	"KEY_RESERVED",
	"KEY_MIN_INTERESTING",
	"KEY_MAX",
	"KEY_CNT",
	"REL_RESERVED",
	"REL_MAX",
	"REL_CNT",
	"ABS_RESERVED",
	"ABS_MAX",
	"ABS_CNT",
})

_DEFINE = re.compile(r"^#define[ \t]+((KEY|BTN|ABS|REL)_\w+)[ \t]+(.+?)[ \t]*(?:/\*.*)?$", re.MULTILINE)
_NUMBER = re.compile(r"0[xX][0-9a-fA-F]+|\d+")


def read_header(text: str) -> tuple[dict[str, dict[str, int]], dict[str, str]]:
	"""Return the tables, each name to its code, and the aliases.

	An alias is a second name for a code. Some are defined as another name, and
	stand for that one. Others repeat a number: those name a group of buttons
	and come just before its first button, which is the one they stand for.

	Raises `ValueError` for a definition of any other form.
	"""
	tables: dict[str, dict[str, int]] = {name: {} for name in TABLES.values()}
	aliases: dict[str, str] = {}
	latest: dict[tuple[str, int], str] = {}
	for name, prefix, value in _DEFINE.findall(text):
		if name in NOT_INPUTS:
			continue
		table = tables[TABLES[prefix]]
		if _NUMBER.fullmatch(value):
			code = int(value, 0)
			group = latest.get((TABLES[prefix], code))
			if group is not None:
				aliases[group] = name
			latest[TABLES[prefix], code] = name
		elif value in table:
			code = table[value]
			aliases[name] = value
		else:
			msg = f"cannot read the value of {name}: {value!r}"
			raise ValueError(msg)
		table[name] = code
	# Point every alias at a name that is not itself an alias.
	for name in aliases:
		while aliases[name] in aliases:
			aliases[name] = aliases[aliases[name]]
	return tables, aliases


def render(tables: dict[str, dict[str, int]], aliases: dict[str, str]) -> str:
	"""Write the tables as a Python module."""
	lines = [
		"# SPDX-FileCopyrightText: 2026 Cláudio Sampaio",
		"# SPDX-License-Identifier: MIT",
		'"""Input names and their numbers. Generated: do not edit.',
		"",
		"Made by `python3 -m sccprofile.generate_input_codes` from the names and numbers",
		"in the Linux kernel's public header `linux/input-event-codes.h`.",
		'"""',
	]
	for title, table in tables.items():
		lines += ["", f"{title}: dict[str, int] = {{", *(f'\t"{name}": {code},' for name, code in table.items()), "}"]
	lines += ["", "ALIASES: dict[str, str] = {", *(f'\t"{name}": "{usual}",' for name, usual in aliases.items()), "}"]
	return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
	"""Command line entry point."""
	ap = argparse.ArgumentParser(
		prog="python3 -m sccprofile.generate_input_codes", description=(__doc__ or "").split("\n")[0],
	)
	ap.add_argument("header", nargs="?", type=Path, default=HEADER, help=f"default {HEADER}")
	ap.add_argument("--check", action="store_true", help="report whether the table is current, and write nothing")
	args = ap.parse_args(argv)
	text = render(*read_header(args.header.read_text(encoding="utf-8")))
	if args.check:
		current = OUTPUT.read_text(encoding="utf-8") == text
		print(f"{OUTPUT.name} {'matches' if current else 'differs from'} {args.header}")
		return 0 if current else 1
	OUTPUT.write_text(text, encoding="utf-8")
	return 0


if __name__ == "__main__":
	sys.exit(main())
