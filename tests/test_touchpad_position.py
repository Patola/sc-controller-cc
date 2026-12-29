"""The centre touchpad's position, from the raw report to the mapper.

A touch is packed as two 12-bit numbers in three bytes, after a byte whose top
bit is set while no finger is on the pad. The Bluetooth path of the DualSense
kept only the low 8 bits of y, so y wrapped four times over the pad.

Over Bluetooth the DualSense sends the pad's own units, from the top left
corner. Every other path scales to the range of the pads, with up positive.
"""
import pytest

from scc_cc.constants import CPAD, STICK_PAD_MAX, STICK_PAD_MIN, SCButtons

try:
	# OSError when libhiddrv is not built, see test_ds5_orientation.py
	from scc_cc.drivers import ds4drv, ds5drv
except (ImportError, OSError) as e:
	pytest.skip("HID drivers unavailable: %s" % (e,), allow_module_level=True)


class FakeMapper:
	def __init__(self):
		self.states = []

	def input(self, controller, old_state, state):
		self.states.append((state.cpad_x, state.cpad_y, bool(state.buttons & SCButtons.CPADTOUCH)))


class FakeHidraw:
	def __init__(self):
		self.report = None

	def read(self, size):
		return self.report


def report(size, offset, x, y, touched=True, report_id=0x01):
	"""A raw report with one touch, whose contact byte is at `offset`."""
	data = bytearray(size)
	data[0] = report_id
	data[offset] = 0x01 if touched else 0x81
	data[offset + 1] = x & 0xFF
	data[offset + 2] = (x >> 8) | ((y & 0x0F) << 4)
	data[offset + 3] = y >> 4
	return data


def ds5_bluetooth():
	c = ds5drv.DS5HidRawController.__new__(ds5drv.DS5HidRawController)
	c._init_orientation()
	c._outputs = {}
	c._old_state = ds5drv.DualSenseBTControllerInput()
	c._hidrawdev = FakeHidraw()
	c.mapper = FakeMapper()

	def send(x, y, touched=True):
		c._hidrawdev.report = report(78, 34, x, y, touched, 0x31)
		c._input()
		return c.mapper.states[-1]
	return send


def ds4_bluetooth():
	c = ds4drv.DS4HidRawController.__new__(ds4drv.DS4HidRawController)
	c._decoder = c._build_bt_decoder()
	c._hidrawdev = FakeHidraw()
	c.mapper = FakeMapper()

	def send(x, y, touched=True):
		c._hidrawdev.report = report(78, 37, x, y, touched, 0x11)
		c._input()
		return c.mapper.states[-1]
	return send


def usb(cls, offset):
	c = cls.__new__(cls)
	if cls is ds5drv.DS5Controller:
		c._init_orientation()
	c._load_hid_descriptor(None, 64, 0, 0, False)
	c.mapper = FakeMapper()

	def send(x, y, touched=True):
		c.input(0, report(64, offset, x, y, touched))
		return c.mapper.states[-1]
	return send


@pytest.mark.parametrize(("x", "y"), [
	(0, 0), (1919, 0), (0, 1079), (1919, 1079), (960, 255), (960, 256), (1234, 777),
])
def test_dualsense_over_bluetooth_sends_the_units_of_the_pad(x, y):
	assert ds5_bluetooth()(x, y) == (x, y, True)


def test_dualsense_over_bluetooth_does_not_wrap():
	send = ds5_bluetooth()
	assert [send(960, y)[1] for y in range(1080)] == list(range(1080))


SCALED = {
	"ds5 usb": (lambda: usb(ds5drv.DS5Controller, 33), 1079),
	"ds4 usb": (lambda: usb(ds4drv.DS4Controller, 35), 942),
	"ds4 bluetooth": (ds4_bluetooth, 942),
}


@pytest.mark.parametrize("name", SCALED)
def test_the_other_paths_scale_the_whole_pad(name):
	build, bottom = SCALED[name]
	send = build()
	assert send(0, 0) == (STICK_PAD_MIN, STICK_PAD_MAX, True)
	assert send(1919, bottom) == (STICK_PAD_MAX, STICK_PAD_MIN, True)
	ys = [send(960, y)[1] for y in range(bottom + 1)]
	assert all(a > b for a, b in zip(ys, ys[1:])), "y must fall all the way down the pad"


@pytest.mark.parametrize("build", [ds5_bluetooth, *(b for b, _ in SCALED.values())], ids=["ds5 bluetooth", *SCALED])
def test_lifting_the_finger_ends_the_touch(build):
	send = build()
	assert send(960, 700)[2]
	assert not send(960, 700, touched=False)[2]


def test_a_gesture_down_the_pad_is_seen_over_bluetooth():
	"""Gestures read CPAD in the pad's own units. With y below 256 the finger
	never left the top row, so no gesture could go up or down."""
	from scc_cc.gestures import GestureDetector

	found = []
	detector = GestureDetector(0, lambda d, gesture: found.append(gesture))
	detector.enable()
	send = ds5_bluetooth()
	for y in range(0, 1080, 10):
		detector.whole(None, *send(300, y)[:2], CPAD)
	detector.whole(None, 0, 0, CPAD)
	assert found == ["DD"]
