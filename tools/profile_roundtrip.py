#!/usr/bin/env python3
"""Check that profiles survive being read and written.

    python3 tools/profile_roundtrip.py                  # default profiles and examples
    python3 tools/profile_roundtrip.py ~/.config/scc-cc/profiles
    python3 tools/profile_roundtrip.py --verbose DIR

This is the acceptance test for any implementation of the profile format --
the one in scc_cc today, and the independent one the Qt interface will carry
(#28). A format is only specified as far as two implementations agree on it,
and the corpus is the only place that agreement can be demonstrated.

Three properties are checked, in increasing strictness:

  parses      the action is understood at all
  stable      writing what was read, then reading that, gives the same text --
              so repeated saves do not drift (#29 is a failure of this)
  faithful    the text written matches the text stored, so a load-and-save
              leaves a profile byte-identical

`faithful` is aspirational: the writer normalises in ways that are harmless
and deliberate, such as spelling KEY_ENTER as Keys.KEY_ENTER. It is reported
rather than enforced, because a change in how much it normalises is worth
noticing.

Run from the repo root.
"""
import argparse
import collections
import glob
import json
import logging
import os
import sys

sys.path.insert(0, os.getcwd())

from scc_cc.gui.parser import GuiActionParser  # noqa: E402

ACTION_KEYS = ("action", "X", "Y", "default")


def actions_in(obj, out):
	"""Every action string in a profile, wherever it is nested."""
	if isinstance(obj, dict):
		for key, value in obj.items():
			if key in ACTION_KEYS and isinstance(value, str):
				out.append(value)
			actions_in(value, out)
	elif isinstance(obj, list):
		for value in obj:
			actions_in(value, out)
	return out


def check(text):
	"""Returns (parses, stable, faithful, detail)."""
	first = GuiActionParser().restart(text).parse()
	if type(first).__name__ == "InvalidAction":
		return False, False, False, "does not parse"
	written = first.to_string()
	second = GuiActionParser().restart(written).parse()
	if type(second).__name__ == "InvalidAction":
		return True, False, False, "writes something it cannot read back"
	again = second.to_string()
	if again != written:
		return True, False, False, "drifts: %r then %r" % (written[:60], again[:60])
	return True, True, written == text.strip(), ""


def main() -> int:
	ap = argparse.ArgumentParser(description=__doc__,
	                             formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument("paths", nargs="*", help="profile files or directories")
	ap.add_argument("-v", "--verbose", action="store_true", help="name every failure")
	args = ap.parse_args()
	logging.disable(logging.ERROR)          # the parser logs every rejection

	files = []
	for path in args.paths or ["default_profiles", "profile_examples"]:
		if os.path.isdir(path):
			files += glob.glob(os.path.join(path, "**", "*.sccprofile"), recursive=True)
		else:
			files.append(path)
	if not files:
		print("no profiles found", file=sys.stderr)
		return 2

	totals = collections.Counter()
	failures = collections.defaultdict(list)
	for path in sorted(files):
		try:
			data = json.load(open(path, encoding="utf-8"))
		except Exception as error:
			totals["unreadable"] += 1
			failures["unreadable"].append((path, str(error)[:70]))
			continue
		totals["profiles"] += 1
		for text in actions_in(data, []):
			totals["actions"] += 1
			parses, stable, faithful, detail = check(text)
			totals["parses"] += parses
			totals["stable"] += stable
			totals["faithful"] += faithful
			if not stable:
				failures["unstable" if parses else "unparsed"].append(
					(os.path.basename(path), detail or text[:70]))

	print("%d profiles, %d action strings" % (totals["profiles"], totals["actions"]))
	for name in ("parses", "stable", "faithful"):
		n = totals[name]
		print("   %-9s %5d  %5.1f%%" % (name, n, 100.0 * n / max(1, totals["actions"])))
	if totals["unreadable"]:
		print("   %-9s %5d  (not valid JSON)" % ("unreadable", totals["unreadable"]))

	for kind in ("unreadable", "unparsed", "unstable"):
		if not failures[kind]:
			continue
		shown = failures[kind] if args.verbose else failures[kind][:5]
		print("\n%s (%d):" % (kind, len(failures[kind])))
		for where, detail in shown:
			print("   %-34s %s" % (where[:34], detail))
		if len(failures[kind]) > len(shown):
			print("   ... and %d more (-v for all)" % (len(failures[kind]) - len(shown)))

	# Unreadable or unparseable is a failure; unfaithful is only reported.
	return 1 if (totals["unreadable"] or totals["actions"] - totals["stable"]) else 0


if __name__ == "__main__":
	sys.exit(main())
