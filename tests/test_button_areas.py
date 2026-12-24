"""The "Key or Button" page may only offer keys the daemon can send.

Its Stop button, on the media row, wrote KEY_STOP. The virtual keyboard did not
have that key, and desktops read it as "Cancel" anyway; the media key is
KEY_STOPCD.
"""
import pytest

try:
	# OSError, not ImportError, when libuinput is unbuilt.
	from scc_cc.actions import MOUSE_BUTTONS, Action, ButtonAction
	from scc_cc.aliases import ALL_BUTTONS
	from scc_cc.gui.area_to_action import AREA_TO_ACTION, action_to_area
	from scc_cc.uinput import Keys, Scans
except (ImportError, OSError) as e:
	pytest.skip("actions unavailable: %s" % (e,), allow_module_level=True)

DEFAULT_GAMEPAD_BUTTONS = ALL_BUTTONS[:11]  # what the default "output" config registers


def test_the_stop_button_writes_the_media_key():
	cls, *params = AREA_TO_ACTION["KEY_STOP"]
	action = cls(*params)
	assert action.to_string() == "button(Keys.KEY_STOPCD)"
	assert action.describe(Action.AC_BUTTON) == "Stop"
	assert action_to_area(action) == "KEY_STOP", "the button must be highlighted when it is in use"


@pytest.mark.parametrize("area", [a for a, v in AREA_TO_ACTION.items() if v[0] is ButtonAction])
def test_every_button_area_can_be_sent(area):
	key = AREA_TO_ACTION[area][1]
	assert key in Scans or key in MOUSE_BUTTONS or key in DEFAULT_GAMEPAD_BUTTONS, Keys(key).name
