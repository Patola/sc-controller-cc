"""What the generic HID driver concludes from a report descriptor.

These guard a regression that no unit test caught and a human did: buttons
silently stopped being detected, and the button field was counted as an extra
axis instead. The cause was that the parser this replaced numbered
GlobalItem.UsagePage and LocalItem.Usage both 0, so hiddrv's test for a Usage
item matched Usage Page items too -- and since buttons are declared with Usage
Minimum/Maximum and never a plain Usage, that collision was the only reason
button detection ever worked.
"""
import pytest

# hiddrv reaches ioctl_opt and the compiled decoder; a lean build environment
# may have neither. A skip, not a failure -- and not importorskip, because an
# unbuilt libhiddrv raises OSError, which that lets through. Raised while
# collecting, it stops the whole suite from running.
try:
	from scc_cc.drivers import hiddrv
except (ImportError, OSError) as e:
	pytest.skip(f"hiddrv is not importable: {e}", allow_module_level=True)


def build(descriptor: bytes, max_size: int = 64):
	controller = object.__new__(hiddrv.HIDController)
	controller._decoder = None
	controller._build_hid_decoder(descriptor, None, max_size)
	return controller._decoder


def axes_of(decoder):
	return {i for i, a in enumerate(decoder.axes) if getattr(a, "mode", 0)}


BUTTONS_THEN_AXES = bytes([
	0x05, 0x01, 0x09, 0x05, 0xA1, 0x01,        # Usage Page (Generic Desktop), Gamepad
	0x05, 0x09,                                 # Usage Page (Button)
	0x19, 0x01, 0x29, 0x08,                     # Usage Minimum (1), Maximum (8)
	0x15, 0x00, 0x25, 0x01,                     # Logical 0..1
	0x75, 0x01, 0x95, 0x08,                     # 8 fields of 1 bit
	0x81, 0x02,                                 # Input (Data,Var,Abs)
	0x05, 0x01,                                 # Usage Page (Generic Desktop)
	0x09, 0x30, 0x09, 0x31,                     # Usage (X), Usage (Y)
	0x15, 0x81, 0x25, 0x7F,                     # Logical -127..127
	0x75, 0x08, 0x95, 0x02,                     # 2 fields of 8 bits
	0x81, 0x02,                                 # Input (Data,Var,Abs)
	0xC0,                                       # End Collection
])


def test_buttons_are_detected_when_declared_by_usage_page():
	"""Buttons carry no Usage item at all -- only a Usage Page and a usage
	range -- so the driver has to notice the page itself."""
	decoder = build(BUTTONS_THEN_AXES)
	assert decoder.buttons.enabled, "buttons declared via Usage Page went undetected"


def test_axes_after_a_button_block_are_still_axes():
	"""X and Y, and nothing else.

	Note this one passes with or without the Usage Page fix: on this
	descriptor the button field is skipped rather than mistaken for an axis.
	Reproducing that needs an axis usage still in scope when the button block
	arrives, as on the Puck. Kept because it pins the expected layout.
	"""
	decoder = build(BUTTONS_THEN_AXES)
	assert axes_of(decoder) == {0, 1}, "expected exactly X and Y"


def test_a_wheel_counts_as_an_axis():
	"""Usage (Wheel) is on the Generic Desktop page and is an axis. The parser
	this replaced missed it; hid-tools agrees that it is there."""
	from scc_cc.lib.hid_report import AXES, GenericDesktopPage
	assert GenericDesktopPage.Wheel in AXES


def test_a_descriptor_with_two_button_blocks_is_rejected():
	"""hiddrv cannot map two separate sets of buttons and says so, rather than
	silently using the second."""
	twice = BUTTONS_THEN_AXES[:-1] + BUTTONS_THEN_AXES[6:-1] + bytes([0xC0])
	with pytest.raises(hiddrv.UnparsableDescriptor):
		build(twice)
