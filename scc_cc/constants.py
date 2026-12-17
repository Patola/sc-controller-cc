# The MIT License (MIT)
#
# Copyright (c) 2015 Stany MARCEL <stanypub@gmail.com>
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.

import logging
from enum import IntEnum
from importlib.metadata import packages_distributions, version


def _resolve_version() -> tuple[str, str]:
	"""Finds which installed distribution provides this package, and its version.

	If SC Controller is updated while the daemon is running, DAEMON_VERSION sent
	by the daemon differs from the one the UI expects and the daemon is
	forcefully restarted.

	Falls back rather than raising. This used to be two bare subscripts, so a
	source tree that had not been installed -- a fresh clone, or this package
	straight after being renamed -- died with KeyError inside the import of a
	core module, which is a graceless way to say "it is not installed".
	"""
	try:
		name = packages_distributions()[__package__][0]
		return name, version(name)
	except Exception:
		logging.getLogger("constants").warning(
			"%s is not an installed distribution; reporting an unknown version. "
			"A daemon and UI from different trees will not detect a mismatch.",
			__package__)
		return __package__, "0.0.0-uninstalled"


distribution_name, DAEMON_VERSION = _resolve_version()

HPERIOD  = 0.02
LPERIOD  = 0.5
DURATION = 1.0

# Constants used when forcing gamepad to read some type of event is needed
FE_STICK   = 1
FE_TRIGGER = 2
FE_PAD     = 3
FE_GYRO    = 4

# Trigger names, pads, etc. These constants are used on multiple places
LEFT   = "LEFT"
RIGHT  = "RIGHT"
CPAD   = "CPAD"
RSTICK = "RSTICK"
DPAD   = "DPAD"
WHOLE  = "WHOLE"
STICK  = "STICK"
GYRO   = "GYRO"
PITCH  = "PITCH"
YAW    = "YAW"
ROLL   = "ROLL"

# Special constants currently used only by menus
SAME    = "SAME"    # Menu is canceled by releasing same button that intiated it
DEFAULT = "DEFAULT" # Default confirm/cancel button. A/B for menus initiated by
                    # button, pad clicking / releasing for menus on pads

# Deadzone modes
CUT     = "CUT"
ROUND   = "ROUND"
LINEAR  = "LINEAR"
MINIMUM = "MINIMUM"

# Hipfire modes
HIPFIRE_NORMAL    = "NORMAL"
HIPFIRE_SENSIBLE  = "SENSIBLE"
HIPFIRE_EXCLUSIVE = "EXCLUSIVE"

PARSER_CONSTANTS = ( LEFT, RIGHT, WHOLE, STICK, GYRO, PITCH,
	YAW, ROLL, DEFAULT, SAME, CUT, ROUND, LINEAR, MINIMUM,
	HIPFIRE_NORMAL, HIPFIRE_SENSIBLE, HIPFIRE_EXCLUSIVE )



class SCButtons(IntEnum):
	RPADTOUCH   = 0b000010000000000000000000000000000
	LPADTOUCH   = 0b000001000000000000000000000000000
	RPAD        = 0b000000100000000000000000000000000
	LPAD        = 0b000000010000000000000000000000000 # Same for stick but without LPadTouch
	RGRIP       = 0b000000001000000000000000000000000
	LGRIP       = 0b000000000100000000000000000000000
	START       = 0b000000000010000000000000000000000
	C           = 0b000000000001000000000000000000000
	BACK        = 0b000000000000100000000000000000000
	A           = 0b000000000000000001000000000000000
	X           = 0b000000000000000000100000000000000
	B           = 0b000000000000000000010000000000000
	Y           = 0b000000000000000000001000000000000
	LB          = 0b000000000000000000000100000000000
	RB          = 0b000000000000000000000010000000000
	LT          = 0b000000000000000000000001000000000
	RT          = 0b000000000000000000000000100000000
	CPADTOUCH   = 0b000000000000000000000000000000100 # Available on DS4 pad
	CPADPRESS   = 0b000000000000000000000000000000010 # Available on DS4 pad
	STICKPRESS  = 0b001000000000000000000000000000000
	RSTICKPRESS = 0b010000000000000000000000000000000
	DOTS        = 0b000000000000000000000000000001000 # Deck only
	RGRIP2      = 0b000000000000000000000000000100000 # Deck only
	LGRIP2      = 0b000000000000000000000000000010000 # Deck only
	LSTICKTOUCH = 1 << 16 # capacitive left-stick touch (Deck / new Steam Controller)
	RSTICKTOUCH = 1 << 17 # capacitive right-stick touch
	LGRIPTOUCH  = 1 << 18 # capacitive left handle grip (Steam Controller only, not Deck)
	RGRIPTOUCH  = 1 << 19 # capacitive right handle grip


# If lpad and stick is used at once, this is sent as
# button with every other packet to signalize that
# value of lpad_x and lpad_y belongs to stick
STICKTILT = 0b10000000000000000000000000000000


class HapticPos(IntEnum):
	"""Specify witch pad or trig is used."""

	RIGHT = 0
	LEFT  = 1
	BOTH  = 2 # emulated


class HapticEffect(IntEnum):
	"""Which kind of haptic effect a HapticData describes.

	CLICK is the only one every controller can do, and the only one a v1
	understands at all; the rest need hardware with a synthesising actuator
	(currently just the Steam Controller 2, output reports 0x83-0x85). A
	driver that does not know an effect should fall back to CLICK rather than
	going silent.
	"""

	CLICK  = 0  # a single tick -- what feedback() has always meant
	TONE   = 1  # sine at a fixed frequency, optionally LFO-modulated
	SWEEP  = 2  # logarithmic frequency sweep between two frequencies
	SCRIPT = 3  # a preset effect stored in the controller firmware


class ControllerFlags(IntEnum):
	"""Used by mapper to workaround some physical differences between Steam Controller and other pads."""

	NONE           =      0 # No flags, default SC.
	HAS_RSTICK     = 1 << 0 # Controller has right stick instead of touchpad
	SEPARATE_STICK = 1 << 1 # Left stick and left pad are using separate axes
	EUREL_GYROS    = 1 << 2 # Gyro sensor values are provided as pitch, yaw
	                        # and roll instead of quaterion. 'q4' is unused
	                        # in such case.
	HAS_CPAD       = 1 << 3 # Controller has DS4-like touchpad in center
	HAS_DPAD       = 1 << 4 # Controller has normal d-pad instead of touchpad
	NO_GRIPS       = 1 << 5 # Controller has no grips
	IS_DECK        = 1 << 6 # Very special case
	HAS_RPAD       = 1 << 7 # Controller has a right touchpad AS WELL AS a right
	                        # stick (Deck, SC2). HAS_RSTICK alone means the stick
	                        # replaced the pad, so code that has to know whether
	                        # the RIGHT slot carries pad or stick data must ask
	                        # right_is_stick() rather than testing HAS_RSTICK.


def right_is_stick(flags: int) -> bool:
	"""True when the RIGHT input slot carries right-stick data rather than a
	touchpad.

	HAS_RSTICK is documented as "right stick INSTEAD OF touchpad" and several
	call sites read it exactly that way -- bypassing the pad-specific handling
	for RIGHT. That is correct for the DS4/DS5, but the Deck and the SC2 have
	both, and for them RIGHT really is a touchpad. Getting this wrong silently
	disables trackball, smoothing, per-pad sensitivity and pad feedback on
	those controllers, since all of them live in the bypassed code.
	"""
	return bool(flags & ControllerFlags.HAS_RSTICK) and not (flags & ControllerFlags.HAS_RPAD)


STICK_PAD_MIN      = -32768
STICK_PAD_MAX      = 32767
STICK_PAD_MIN_HALF = STICK_PAD_MIN / 3
STICK_PAD_MAX_HALF = STICK_PAD_MAX / 3
STICK_PAD_RES      = STICK_PAD_MAX - (STICK_PAD_MIN)

# Take async 360 stick axes into account
OUTPUT_360_STICK_MAX = 32767
OUTPUT_360_STICK_MIN = -32768
OUTPUT_360_STICK_RES = OUTPUT_360_STICK_MAX - (OUTPUT_360_STICK_MIN)

CPAD_MIN   = 0
CPAD_X_MAX = 1916
CPAD_Y_MAX = 930

STICK_PAD_MIN_HALF     = STICK_PAD_MIN / 3
TRIGGER_MIN            = 0
TRIGGER_HALF           = 50
TRIGGER_CLICK          = 254 # Values under this are generated until trigger clicks
TRIGGER_MAX            = 255
BASE_STICK_MOUSE_SPEED = 1000 # Pixels per second
