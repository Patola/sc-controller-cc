#!/usr/bin/env python3
"""Convert glade/*.glade to GTK4 .ui, as far as that can be automated.

    python3 tools/glade_to_gtk4.py                 # report on every file
    python3 tools/glade_to_gtk4.py -o /tmp/ui      # and write the results
    python3 tools/glade_to_gtk4.py glade/about.glade

`gtk4-builder-tool simplify --3to4` is a first pass, not a converter: it
reports the properties GTK4 has removed and then leaves them in the output, so
its exit code says nothing about whether the result loads. Every file it
produced failed on the first such property.

So GTK4 itself is used as the oracle. Load the converted file, delete whatever
line the error names, retry. GTK knows exactly what it will not accept, which
beats keeping a hand-written list of removed properties in step with it.

What this cannot do, and nobody should expect it to (see issue #12):

  * `<signal>` for GTK3 event signals -- key-press-event and friends. They are
    removed here and have to be reattached in Python as event controllers.
  * widgets GTK4 dropped, such as GtkButtonBox. Reported, not fixed.
  * anything about appearance. A file that loads can still be wrong: a dropped
    use-stock leaves the stock id showing as a button label, a dropped
    HeaderBar title vanishes, a dropped no-show-all makes a hidden widget
    appear. Converted dialogs need a human to look at them.
"""
import argparse
import glob
import os
import pathlib
import re
import subprocess
import sys

import gi

gi.require_version("Gtk", "4.0")
from gi.repository import GLib, Gtk  # noqa: E402

LOAD_ERROR = re.compile(r":(\d+):\d+ (.*)")


def simplify(src: str) -> tuple[str, list[str]]:
	"""Run gtk4-builder-tool. Returns the converted text and its warnings."""
	p = subprocess.run(["gtk4-builder-tool", "simplify", "--3to4", src],
	                   capture_output=True, text=True)
	if p.returncode != 0:
		raise RuntimeError("gtk4-builder-tool failed on %s:\n%s" % (src, p.stderr))
	return p.stdout, [l for l in p.stderr.split("\n") if l.strip()]


def strip_until_it_loads(text: str, limit: int = 2000) -> tuple[str, list[str], list[str], str | None]:
	"""Delete what GTK4 refuses, one line at a time, until the file loads.

	Returns (text, properties removed, signals removed, blocker). A blocker is
	something that is not a single line to delete -- a widget GTK4 dropped,
	usually -- and means the file needs hand work.
	"""
	props: list[str] = []
	signals: list[str] = []
	for _ in range(limit):
		try:
			Gtk.Builder().add_from_string(text)
			return text, props, signals, None
		except GLib.Error as error:
			match = LOAD_ERROR.search(error.message)
			if not match:
				return text, props, signals, error.message
			index = int(match.group(1)) - 1
			lines = text.split("\n")
			if index >= len(lines):
				return text, props, signals, error.message
			line = lines[index].strip()
			if line.startswith("<property"):
				props.append(match.group(2))
			elif line.startswith("<signal"):
				signals.append(re.search(r'name="([^"]+)"', line).group(1))
			else:
				# not a line we can simply drop: a removed widget, usually
				return text, props, signals, match.group(2)
			del lines[index]
			text = "\n".join(lines)
	return text, props, signals, "gave up after %d removals" % limit


def convert(src: str, outdir: str | None) -> bool:
	name = os.path.basename(src).replace(".glade", "")
	text, _warnings = simplify(src)
	# Handlers are resolved by name at load time and this script has none, so
	# signals are dropped before loading rather than tripping over every one.
	signals_declared = re.findall(r'<signal name="([^"]+)"', text)
	text = "\n".join(l for l in text.split("\n") if "<signal " not in l)
	text, props, _s, blocker = strip_until_it_loads(text)

	if blocker:
		print("  %-26s NEEDS HAND WORK  %s" % (name, blocker[:52]))
	else:
		print("  %-26s converts         -%d properties, %d signals to reattach"
		      % (name, len(props), len(signals_declared)))
		if outdir:
			pathlib.Path(outdir).mkdir(parents=True, exist_ok=True)
			pathlib.Path(outdir, name + ".ui").write_text(text)
	return not blocker


def main() -> int:
	ap = argparse.ArgumentParser(description=__doc__,
	                             formatter_class=argparse.RawDescriptionHelpFormatter)
	ap.add_argument("files", nargs="*", help="defaults to every file under glade/, recursively")
	ap.add_argument("-o", "--outdir", help="write converted .ui here (default: report only)")
	args = ap.parse_args()

	files = args.files or sorted(glob.glob("glade/**/*.glade", recursive=True))
	ok = sum(convert(f, args.outdir) for f in files)
	print("\n%d/%d convert without hand work." % (ok, len(files)))
	print("Loading is not correctness: every converted dialog still needs looking at.")
	return 0


if __name__ == "__main__":
	sys.exit(main())
