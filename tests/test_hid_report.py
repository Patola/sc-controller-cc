"""The HID report-descriptor parser.

The module under test was written from the USB HID 1.11 specification, so the
cases below are written from it too: the item encoding of section 6.2.2, and
the signedness the specification gives each item. The descriptors at the end
are real ones, read from hardware, and are here as regression material -- the
code they replaced had no tests at all.
"""
import pytest

from scc_cc.lib.hid_report import (
	AXES,
	Collection,
	GenericDesktopPage,
	GlobalItem,
	ItemType,
	LocalItem,
	MainItem,
	UsagePage,
	parse_items,
	parse_report_descriptor,
)

# -- item encoding, section 6.2.2 -------------------------------------------


def test_bsize_of_three_means_four_bytes():
	"""bSize is 0, 1, 2, 3 for 0, 1, 2 and *4* bytes -- the one encoding in
	the item header that is not simply its own value."""
	items = list(parse_items(bytes([0x75 | 0x03, 0x11, 0x22, 0x33, 0x44])))
	assert items == [(0x74, 0x44332211, 4)]


@pytest.mark.parametrize(("bsize", "data", "value"), [
	(0, b"", 0),
	(1, b"\x08", 8),
	(2, b"\x00\x01", 256),
])
def test_data_is_little_endian(bsize, data, value):
	items = list(parse_items(bytes([0x74 | bsize]) + data))
	assert items == [(0x74, value, len(data))]


def test_long_items_are_skipped():
	"""0xFE introduces a long item: length, tag, then that many bytes. The
	specification defines none, so the parser steps over it."""
	descriptor = bytes([0xFE, 0x03, 0x00, 0xAA, 0xBB, 0xCC]) + bytes([0x75, 0x08])
	assert list(parse_items(descriptor)) == [(0x74, 8, 1)]


def test_a_truncated_descriptor_stops_cleanly():
	"""Hardware is allowed to be broken; the parser is not allowed to crash."""
	assert list(parse_items(bytes([0x75]))) == []            # prefix, no data
	assert list(parse_items(bytes([0x75 | 0x02, 0x01]))) == []  # two bytes promised, one given


# -- the decoding the specification asks for --------------------------------


def test_logical_bounds_are_signed():
	"""Logical Minimum and Maximum are signed. 0x81 in one byte is -127."""
	out = dict(parse_report_descriptor(bytes([0x15, 0x81, 0x25, 0x7F])))
	assert out[GlobalItem.LogicalMinimum] == -127
	assert out[GlobalItem.LogicalMaximum] == 127


def test_usage_bounds_are_unsigned():
	"""Usage Minimum and Maximum are unsigned, unlike the logical bounds."""
	out = dict(parse_report_descriptor(bytes([0x19, 0x01, 0x29, 0xFF])))
	assert out[LocalItem.UsageMinimum] == 1
	assert out[LocalItem.UsageMaximum] == 255


def test_report_size_and_count_survive_as_integers():
	out = dict(parse_report_descriptor(bytes([0x75, 0x08, 0x95, 0x40])))
	assert out[GlobalItem.ReportSize] == 8
	assert out[GlobalItem.ReportCount] == 64


def test_usage_is_resolved_against_the_page_in_force():
	out = parse_report_descriptor(bytes([0x05, 0x01, 0x09, 0x30, 0x09, 0x39]))
	usages = [v for t, v in out if t == LocalItem.Usage]
	assert usages == [GenericDesktopPage.X, GenericDesktopPage.Hatswitch]


def test_button_usages_report_the_page():
	"""Buttons are numbered rather than named, and the driver only needs to
	know that a field is a button at all."""
	out = parse_report_descriptor(bytes([0x05, 0x09, 0x09, 0x01]))
	assert (LocalItem.Usage, UsagePage.ButtonPage) in out


def test_a_four_byte_usage_carries_its_own_page():
	"""A 32-bit usage is page in the high half, usage in the low half, and
	overrides whatever Usage Page is in force."""
	out = parse_report_descriptor(bytes([0x05, 0x09, 0x0B, 0x30, 0x00, 0x01, 0x00]))
	assert (LocalItem.Usage, GenericDesktopPage.X) in out


def test_input_items_reduce_to_data_or_constant():
	out = parse_report_descriptor(bytes([0x81, 0x02, 0x81, 0x03]))
	assert [v for t, v in out if t == MainItem.Input] == [ItemType.Data, ItemType.Constant]


def test_collections_are_named():
	out = dict(parse_report_descriptor(bytes([0xA1, 0x01])))
	assert out[MainItem.Collection] == Collection.Application


def test_the_axis_list_is_the_generic_desktop_analogue_usages():
	assert GenericDesktopPage.X in AXES
	assert GenericDesktopPage.Hatswitch not in AXES   # a hat is handled separately
	assert UsagePage.ButtonPage not in AXES


# -- real descriptors, as regression material -------------------------------

STEAM_CONTROLLER = bytes.fromhex(
	"0600ff0901a101150026ff00750895400901810295400901910295400901b102c0")

STEAM_CONTROLLER_PUCK = bytes.fromhex(
	"0600ff0902a1018542150026ff0075089535094281028579150026ff0075089501097981"
	"028501953f0901b1028502953f0901b102c0")

A_TOUCHPAD = bytes.fromhex(
	"0601ff0900a180850a150026ff007508951f0900810209009102c006eaff0900a18085ea"
	"150026ff00750895070900b102c0")

A_VENDOR_DEVICE = bytes.fromhex(
	"05010900a101150025ff190029ff954075088102190029ff9102c0")

REAL = {
	"steam controller": STEAM_CONTROLLER,
	"steam controller puck": STEAM_CONTROLLER_PUCK,
	"a touchpad": A_TOUCHPAD,
	"a vendor device": A_VENDOR_DEVICE,
}


@pytest.mark.parametrize("name", sorted(REAL))
def test_real_descriptors_parse_and_balance(name):
	out = parse_report_descriptor(REAL[name])
	assert out, name
	opened = sum(1 for t, _ in out if t == MainItem.Collection)
	closed = sum(1 for t, _ in out if t == MainItem.EndCollection)
	assert opened == closed, "%s: %d collections opened, %d closed" % (name, opened, closed)


def test_the_steam_controller_reports_sixty_four_byte_reports():
	"""Its three reports are 64 bytes of 8 bits, which is what the driver
	reads off this descriptor."""
	out = parse_report_descriptor(STEAM_CONTROLLER)
	assert (GlobalItem.ReportSize, 8) in out
	assert (GlobalItem.ReportCount, 64) in out


def test_the_puck_declares_report_ids():
	out = parse_report_descriptor(STEAM_CONTROLLER_PUCK)
	ids = [v for t, v in out if t == GlobalItem.ReportID]
	assert ids == [0x42, 0x79, 0x01, 0x02]
