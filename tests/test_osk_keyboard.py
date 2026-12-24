"""The on-screen keyboard has to connect, take the controller and show its hints.

All three used the old package name and raised NameError: the hints for any
controller, and the cursor setup for the ones with a touchpad in the middle
(DS4, DS5), which happens before the keyboard locks the controller.
"""
import os

import pytest
from test_action_editor import make_editor

pytestmark = pytest.mark.skipif(
	not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"),
	reason="needs a display; try xvfb-run",
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILE = os.path.join(ROOT, "default_profiles", ".scc-osd.keyboard.sccprofile")


class FakeController:
	"""What the keyboard uses of a connected controller."""

	def __init__(self, flags, config):
		self.flags, self.config, self.locked = flags, config, ()

	def is_connected(self):
		return True

	def connect(self, *a):
		return 0

	def get_flags(self):
		return self.flags

	def load_gui_config(self, path):
		from scc_cc.gui.daemon_manager import ControllerManager

		self.get_gui_config_file = lambda: self.config
		return ControllerManager.load_gui_config(self, path)

	def get_button_name(self, config, button):
		from scc_cc.gui.daemon_manager import ControllerManager

		return ControllerManager.get_button_name(config, button)

	def lock(self, success, failure, *what):
		self.locked = what


def connect(monkeypatch, flags, config):
	make_editor()  # settles the Gtk version
	import scc_cc.osd.keyboard as keyboard
	from scc_cc.actions import Action

	monkeypatch.setenv("SCC_CC_SHARED", ROOT)
	monkeypatch.setattr(keyboard, "find_profile", lambda name: PROFILE)
	kb = keyboard.Keyboard()
	assert kb.parse_argumets(["osd-keyboard", os.path.join(ROOT, "images", "keyboard.svg")])
	kb._create_background()
	kb.load_profile()
	controller = FakeController(flags, config)
	kb.choose_controller = lambda dm: setattr(kb, "_controller", controller) or controller
	kb.on_daemon_connected()
	Action.unregister_prefix("OSK")
	return kb, controller


def test_two_pads(monkeypatch):
	kb, controller = connect(monkeypatch, 0, None)
	assert "LEFT" in controller.locked and "CPAD" not in controller.locked
	left, right = kb.background._help_lines
	assert ("Y", "Hide") in left
	assert ("A", "Enter") in right


@pytest.mark.parametrize("config", ["ds4-config.json", "ds5-config.json"])
def test_touchpad_in_the_middle(monkeypatch, config):
	from scc_cc.constants import CPAD, ControllerFlags, SCButtons

	kb, controller = connect(monkeypatch, ControllerFlags.HAS_CPAD | ControllerFlags.NO_GRIPS, config)
	assert CPAD in controller.locked and "LEFT" not in controller.locked
	assert kb.profile.pads[CPAD].to_string() == "OSK.cursor(CPAD)"
	assert kb.profile.buttons[SCButtons.CPADPRESS].to_string() == "OSK.press(CPAD)"
	assert list(kb._hovers) == [kb.cursors[CPAD]]
	assert any(kb.background._help_lines)
