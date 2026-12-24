"""How the daemon starts this program's own tools from a menu.

"Display Current Bindings" has to be told which controller asked for it.
Otherwise it shows the bindings of the first one connected, and listens to
that one for the button that closes it. The daemon still compared against the
command's name from before the rename, so it never passed the controller on.
"""
import pytest

try:
	from scc_cc import sccdaemon
	from scc_cc.special_actions import ShellCommandAction
except (ImportError, OSError) as e:
	pytest.skip("daemon unavailable: %s" % (e,), allow_module_level=True)


class FakeController:
	def get_id(self):
		return "second"


class FakeMapper:
	def __init__(self, controller):
		self.controller = controller

	def get_controller(self):
		return self.controller


@pytest.fixture
def start(monkeypatch):
	started = []
	monkeypatch.setattr(sccdaemon.subprocess, "Popen", lambda cmd, **kw: started.append((cmd, kw)))
	monkeypatch.setattr(sccdaemon, "find_binary", lambda name: name)
	monkeypatch.setattr(sccdaemon, "find_python", lambda: "python")

	def run(command, controller=FakeController()):
		sccdaemon.SCCDaemon.on_sa_shell(None, FakeMapper(controller), ShellCommandAction(command))
		return started.pop()

	return run


def show_bindings_command():
	"""The command of the menu item, so that renaming only one of them fails."""
	tomllib = pytest.importorskip("tomllib")
	import os

	root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
	with open(os.path.join(root, "pyproject.toml"), "rb") as f:
		scripts = tomllib.load(f)["project"]
	names = {**scripts.get("scripts", {}), **scripts.get("gui-scripts", {})}
	return next(name for name in names if name.endswith("osd-show-bindings"))


def test_show_bindings_is_told_which_controller_asked(start):
	name = show_bindings_command()
	assert start(name) == (["python", name, "--controller", "second"], {})


def test_a_chosen_controller_is_kept(start):
	name = show_bindings_command()
	assert start(name + " --controller first") == (["python", name, "--controller", "first"], {})


def test_no_controller_and_other_tools_get_nothing_extra(start):
	name = show_bindings_command()
	assert start(name, controller=None) == (["python", name], {})
	assert start("sc-controller-cc --osd") == (["python", "sc-controller-cc", "--osd"], {})


def test_other_commands_go_through_the_shell(start):
	assert start("echo hi | cat") == ("echo hi | cat", {"shell": True})
