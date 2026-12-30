"""The centre touchpad's position, from the raw report to the mapper.

A touch is packed as two 12-bit numbers in three bytes, after a byte whose top
bit is set while no finger is on the pad. The Bluetooth path of the DualSense
kept only the low 8 bits of y, so y wrapped four times over the pad, and it was
the only path that did not scale to the range of the other pads.
"""
import pytest

from scc_cc.constants import CPAD, STICK_PAD_MAX, STICK_PAD_MIN, SCButtons
from scc_cc.gestures import GestureDetector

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


PATHS = {
	"ds5 bluetooth": (ds5_bluetooth, 1079),
	"ds5 usb": (lambda: usb(ds5drv.DS5Controller, 33), 1079),
	"ds4 usb": (lambda: usb(ds4drv.DS4Controller, 35), 942),
	"ds4 bluetooth": (ds4_bluetooth, 942),
}


@pytest.fixture(params=PATHS)
def path(request):
	build, bottom = PATHS[request.param]
	return build(), bottom


def test_the_whole_pad_covers_the_whole_range(path):
	send, bottom = path
	assert send(0, 0) == (STICK_PAD_MIN, STICK_PAD_MAX, True)
	assert send(1919, bottom) == (STICK_PAD_MAX, STICK_PAD_MIN, True)
	ys = [send(960, y)[1] for y in range(bottom + 1)]
	assert all(a > b for a, b in zip(ys, ys[1:])), "y must fall all the way down the pad"


def test_the_dualsense_is_the_same_over_usb_and_bluetooth():
	over_usb, over_bluetooth = PATHS["ds5 usb"][0](), ds5_bluetooth()
	for x, y in ((0, 0), (960, 255), (960, 256), (1234, 777), (1919, 1079)):
		assert over_usb(x, y) == over_bluetooth(x, y)


def test_no_place_on_the_pad_looks_like_a_lifted_finger(path):
	"""Actions take 0, 0 to mean that the finger is gone."""
	send, bottom = path
	assert all(send(x, bottom // 2 + dy)[:2] != (0, 0) for x in range(950, 970) for dy in range(-5, 6))


def test_lifting_the_finger_ends_the_touch(path):
	send, _ = path
	assert send(960, 700)[2]
	assert not send(960, 700, touched=False)[2]


@pytest.mark.parametrize(("start", "end", "gesture"), [
	((0.15, 0), (0.15, 1), "DD"),
	((0.15, 1), (0.15, 0), "UU"),
	((0, 0.15), (1, 0.15), "RR"),
	((1, 0.15), (0, 0.15), "LL"),
])
def test_gestures_go_the_way_the_finger_does(path, start, end, gesture):
	send, bottom = path
	found = []
	detector = GestureDetector(0, lambda d, g: found.append(g))
	detector.enable()
	for i in range(101):
		x, y = (a + (b - a) * i / 100 for a, b in zip(start, end))
		detector.whole(None, *send(int(x * 1919), int(y * bottom))[:2], CPAD)
	detector.whole(None, 0, 0, CPAD)
	assert found == [gesture]
