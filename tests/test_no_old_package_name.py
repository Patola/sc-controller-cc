"""Nothing may use the old package name.

Renaming the package from scc to scc_cc missed seven uses of
`scc.osd.osk_actions`. They import fine and fail only when reached, so nothing
noticed: "Edit Bindings" in the OSD menu opened no window, and the on-screen keyboard's
hints and its DS4/DS5 cursor setup had the same mistake.
"""
import ast
import os

import pytest

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scc_cc")
FILES = sorted(
	os.path.relpath(os.path.join(path, name), ROOT)
	for path, trash, names in os.walk(ROOT) for name in names if name.endswith(".py")
)


@pytest.mark.parametrize("filename", FILES)
def test_the_old_package_name_is_not_used(filename):
	with open(os.path.join(ROOT, filename), encoding="utf-8") as f:
		tree = ast.parse(f.read())
	used = [n.lineno for n in ast.walk(tree) if isinstance(n, ast.Name) and n.id == "scc"]
	used += [
		n.lineno for n in ast.walk(tree)
		if isinstance(n, ast.Import) and any(a.name.split(".")[0] == "scc" for a in n.names)
		or isinstance(n, ast.ImportFrom) and not n.level and n.module.split(".")[0] == "scc"
	]
	assert not used, "%s still uses 'scc' on lines %s" % (filename, used)


@pytest.mark.skipif(
	not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"),
	reason="needs a display; try xvfb-run",
)
def test_the_edit_bindings_window_opens(monkeypatch, tmp_path):
	"""What `sc-controller-cc --osd` runs. It raised NameError before the window."""
	from test_action_editor import make_editor

	make_editor()  # settles the Gtk version
	import scc_cc.gui.app as app
	import scc_cc.gui.osk_binding_editor as osk
	from scc_cc.actions import Action

	shown = []

	class FakeEditor:
		def __init__(self, app):
			self.window = self

		def connect(self, *a):
			pass

		def show(self, transient_for):
			shown.append(transient_for)

	class FakeApp:
		pass

	monkeypatch.setattr(osk, "OSKBindingEditor", FakeEditor)
	monkeypatch.setattr(app, "get_config_path", lambda: str(tmp_path))
	app.App.open_osk_editor(FakeApp())
	Action.unregister_prefix("OSK")
	assert shown == [None]


def test_the_daemon_stops_helpers_by_the_name_it_starts_them_with():
	"""Removing the last auto-switch rule asked for the old name, matched
	nothing, and so the daemon started the auto-switcher again 5 s later."""
	with open(os.path.join(ROOT, "sccdaemon.py"), encoding="utf-8") as f:
		calls = [n for n in ast.walk(ast.parse(f.read())) if isinstance(n, ast.Call)]

	def names(function):
		return {
			c.args[0].value for c in calls
			if getattr(c.func, "id", getattr(c.func, "attr", None)) == function and isinstance(c.args[0], ast.Constant)
		}

	assert names("_remove_subproccess")
	assert names("_remove_subproccess") <= names("Subprocess")
