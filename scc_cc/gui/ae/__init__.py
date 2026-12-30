#!/usr/bin/env python3
"""ae - Action Editor components"""

import logging
import os

from gi.repository import Gdk, GLib, Gtk

from scc_cc.actions import Action, NoAction, XYAction
from scc_cc.constants import ControllerFlags, SCButtons, right_is_stick
from scc_cc.gui.editor import ComboSetter
from scc_cc.profile import Profile
from scc_cc.tools import _, ensure_size

log = logging.getLogger("AE")

# Rear-paddle display names. On controllers whose four rear paddles are
# physically labeled L4/L5/R4/R5 (Steam Controller 2, Steam Deck) the generic
# "Left Grip (2)" naming is confusing -- especially on the SC2, where "grip"
# reads as the capacitive handle sensor instead. The Steam Controller v1's
# LGRIP/RGRIP are its squeeze grips and keep the "Left/Right Grip" naming.
PADDLE_TYPES = ("sc2", "deck")
PADDLE_NAMES = {
	SCButtons.LGRIP: "L4",
	SCButtons.RGRIP: "R4",
	SCButtons.LGRIP2: "L5",
	SCButtons.RGRIP2: "R5",
}


# Controllers whose actuators can synthesise waveforms, and so can play the
# tone / sweep / firmware-script haptic effects rather than only a click.
HAPTIC_EFFECT_TYPES = ("sc2",)


def controller_type(app):
	"""get_type() of the controller the GUI is currently editing, or None."""
	try:
		c = app.profile_switchers[0].get_controller() if app else None
		return c.get_type() if c else None
	except Exception:
		return None


def right_slot_is_stick(app) -> bool:
	"""True when this controller's RIGHT pad slot actually carries a stick.

	The DS4 and DS5 have no touchpad in that slot and deliver their right STICK
	there, so the editor opens a "Right Pad" dialog for what is really a stick.
	Reads the flags the daemon reports rather than matching type names, so it
	cannot drift from what the drivers actually set.
	"""
	try:
		c = app.profile_switchers[0].get_controller() if app else None
		return right_is_stick(c.get_flags()) if c else False
	except Exception:
		return False


def click_works(app, id) -> bool:
	"""False where click() can do nothing with the current controller.

	Pressing a stick is known to click() only on the first Steam Controller,
	where the stick shares its axes and its button with the left pad, and on
	sticks that are in the place of the right pad.

	Without a controller there is nothing to say it does not work.
	"""
	if id in (Profile.RSTICK, Profile.DPAD):
		return False
	if id == Profile.STICK:
		try:
			c = app.profile_switchers[0].get_controller() if app else None
			return not (c and c.get_flags() & ControllerFlags.SEPARATE_STICK)
		except Exception:
			return True
	return True


def has_haptic_effects(app) -> bool:
	"""True if the current controller can play more than a plain click.

	Used to hide the effect chooser rather than offering options that would
	silently degrade to a click on hardware that cannot synthesise them.

	An UNKNOWN controller counts as capable. There are three states here, not
	two: a controller that supports effects, one that does not, and no
	controller at all -- daemon not running, or the pad simply switched off.
	Treating the third like the second hid the chooser from anyone editing a
	profile with their controller off, which is an ordinary thing to do and
	says nothing about the hardware the profile is for. Offering an effect
	that later degrades to a click is a far smaller harm than making a
	feature vanish depending on whether a controller happened to be awake.
	"""
	ctype = controller_type(app)
	if ctype is None:
		return True
	return ctype in HAPTIC_EFFECT_TYPES


def button_label(app, button, default):
	"""Per-controller display name for a button: the rear paddles are
	L4/L5/R4/R5 on paddle controllers (sc2/deck), the default (grip) name
	elsewhere. `app` may be None (falls back to the default label)."""
	ctype = None
	try:
		c = app.profile_switchers[0].get_controller() if app else None
		ctype = c.get_type() if c else None
	except Exception:
		pass
	if ctype in PADDLE_TYPES and button in PADDLE_NAMES:
		return PADDLE_NAMES[button]
	return default


# Buttons that only SOME controllers have and whose presence is reliably
# recorded in the controller's gui config "buttons" capability list (sc2 and
# deck ship configs; everything else falls back to DEFAULT_BUTTONS, which
# correctly lacks these). Only these are ever filtered out of button lists --
# filtering arbitrary buttons against the capability list would wrongly hide
# valid entries on configless controllers (e.g. the DS4's stick presses).
OPTIONAL_BUTTONS = {
	SCButtons.LGRIP2, SCButtons.RGRIP2,
	SCButtons.LGRIPTOUCH, SCButtons.RGRIPTOUCH,
	SCButtons.LSTICKTOUCH, SCButtons.RSTICKTOUCH,
}


def button_available(app, button) -> bool:
	"""True unless `button` is an optional extra (OPTIONAL_BUTTONS) that the
	currently displayed controller's capability list does not include."""
	if button not in OPTIONAL_BUTTONS:
		return True
	try:
		available = app.background.get_config()["buttons"] if app else None
	except Exception:
		available = None
	if not available:
		return True
	from scc_cc.tools import nameof
	return nameof(button) in available


class AEComponent(ComboSetter):
	GLADE = None
	NAME = None
	PRIORITY = 0
	# Bit mask of contexes (Action.AC_BUTTON | Action.AC_TRIGGER...) that this
	# compoment can handle.
	CTXS = 0

	def __init__(self, app, editor):
		self.app = app
		self.editor = editor
		self.loaded = False

	def get_button_title(self):
		raise Exception("Implement me!")

	# TODO: Rename this to on_shown
	def shown(self):
		"""Called after user switches TO page"""

	# TODO: Rename this to on_shown
	def hidden(self):
		"""Called after user switches AWAY from page"""

	def on_ok(self, action):
		"""Called when user presses OK, after action is send to main window
		"""

	def load(self):
		"""Performs whatever component needs to get loaded.
		Can be called multiple times without breaking anything, but returns
		True when called first time and then False every to signalize repeated
		call.
		"""
		if self.loaded:
			return False
		self.builder = Gtk.Builder()
		self.builder.add_from_file(os.path.join(self.app.gladepath, self.GLADE))
		self.widget = self.builder.get_object(self.NAME)
		self.builder.connect_signals(self)
		self.loaded = True
		return True

	def is_loaded(self):
		return self.loaded

	def handles(self, mode, action):
		"""Returns True if component can display and edit specified action.
		If more than one component returns True from 'handles',
		higher PRIORITY is used
		"""
		return False

	def set_action(self, mode, action):
		"""Setups component widgets to display currently set action.
		"""

	def modifier_updated(self):
		"""Called when values of any modifier is changed.
		"""

	def get_widget(self):
		return self.widget


def describe_action(mode, cls, v):
	"""Returns action description with 'v' as parameter, unless unless v is None.
	Returns "not set" if v is None
	"""
	if v is None or type(v) in (
		int,
		float,
		str,
	):
		return _("(not set)")
	if isinstance(v, Action):
		if not mode:
			dsc = v.describe(Action.AC_STICK if cls == XYAction else Action.AC_BUTTON)
		else:
			dsc = v.describe(mode)

		if "\n" in dsc:
			dsc = "<small>" + "\n".join(dsc.split("\n")[0:2]) + "</small>"
		return dsc
	return (cls(v)).describe(mode)
