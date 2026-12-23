"""Parsing of USB HID report descriptors.

Written from the published specification -- USB Device Class Definition for
Human Interface Devices (HID) version 1.11, section 6.2.2, "Report Descriptor"
-- and from the usage tables that accompany it. It is a clean-room
replacement for the parser in hidparse.py, which was derived from a source
that carries no licence at all (see issue #27 in sc-controller-cc and the
corresponding report upstream): Winfred Lu's rd-parser.py, published on a blog
with no licence statement and unavailable since 2018.

Nothing here was copied from that code, or from hidparse.py. The item format
below is a direct reading of §6.2.2; the enum values are constants defined by
the specification and its usage tables.

Item format, for reference:

    A short item is a one-byte prefix followed by 0, 1, 2 or 4 bytes of data.

        bits 0-1  bSize   length of the data: 0, 1, 2 or 4 bytes (3 means 4)
        bits 2-3  bType   0 Main, 1 Global, 2 Local, 3 Reserved
        bits 4-7  bTag    which item, within that type

    A long item has the prefix 0xFE, then a data length byte, then a tag byte,
    then that many bytes of data. The specification defines no long items, so
    they are skipped.
"""
from __future__ import annotations

from enum import IntEnum

__all__ = [
	"AXES", "ButtonPage", "Collection", "GenericDesktopPage", "GlobalItem",
	"ItemType", "LocalItem", "MainItem", "UsagePage", "Unit",
	"parse_items", "parse_report_descriptor",
]


class MainItem(IntEnum):
	"""Main item tags, as the one-byte prefix with bSize cleared."""

	Input = 0x80
	Output = 0x90
	Collection = 0xA0
	Feature = 0xB0
	EndCollection = 0xC0


class GlobalItem(IntEnum):
	"""Global item tags: state that persists until changed."""

	UsagePage = 0x04
	LogicalMinimum = 0x14
	LogicalMaximum = 0x24
	PhysicalMinimum = 0x34
	PhysicalMaximum = 0x44
	UnitExponent = 0x54
	Unit = 0x64
	ReportSize = 0x74
	ReportID = 0x84
	ReportCount = 0x94
	Push = 0xA4
	Pop = 0xB4


class LocalItem(IntEnum):
	"""Local item tags: state that applies to the next main item only."""

	Usage = 0x08
	UsageMinimum = 0x18
	UsageMaximum = 0x28
	DesignatorIndex = 0x38
	DesignatorMinimum = 0x48
	DesignatorMaximum = 0x58
	StringIndex = 0x78
	StringMinimum = 0x88
	StringMaximum = 0x98
	Delimiter = 0xA8


class ItemType(IntEnum):
	"""The data bits of an Input, Output or Feature item.

	Bit 0 distinguishes a field that carries data from one that is padding;
	those are the two this project needs, and the rest are named for the
	reader's benefit.
	"""

	Data = 0x00
	Constant = 0x01
	Array = 0x00
	Variable = 0x02
	Absolute = 0x00
	Relative = 0x04
	NoWrap = 0x00
	Wrap = 0x08
	Linear = 0x00
	NonLinear = 0x10
	PreferredState = 0x00
	NoPreferred = 0x20
	NoNullPosition = 0x00
	NullState = 0x40
	NonVolatile = 0x00
	Volatile = 0x80


class Collection(IntEnum):
	Physical = 0x00
	Application = 0x01
	Logical = 0x02
	Report = 0x03
	NamedArray = 0x04
	UsageSwitch = 0x05
	UsageModifier = 0x06


class UsagePage(IntEnum):
	"""Usage page identifiers from the HID usage tables."""

	Undefined = 0x00
	GenericDesktopPage = 0x01
	SimulationControlsPage = 0x02
	VRControlsPage = 0x03
	SportControlsPage = 0x04
	GameControlsPage = 0x05
	GenericDeviceControlsPage = 0x06
	KeyboardKeypadPage = 0x07
	LedPage = 0x08
	ButtonPage = 0x09
	OrdinalPage = 0x0A
	TelephonyDevicePage = 0x0B
	ConsumerPage = 0x0C
	DigitizersPage = 0x0D
	HapticsPage = 0x0E
	UnicodePage = 0x10
	AlphanumericDisplayPage = 0x14
	SensorPage = 0x20
	MedicalInstrumentPage = 0x40
	VendorPage = 0xFF00


class GenericDesktopPage(IntEnum):
	"""Usages on the Generic Desktop page, which is where sticks and pads live."""

	Undefined = 0x00
	Pointer = 0x01
	Mouse = 0x02
	Joystick = 0x04
	Gamepad = 0x05
	Keyboard = 0x06
	Keypad = 0x07
	MultiAxisController = 0x08
	TabletPCSystemControls = 0x09
	X = 0x30
	Y = 0x31
	Z = 0x32
	Rx = 0x33
	Ry = 0x34
	Rz = 0x35
	Slider = 0x36
	Dial = 0x37
	Wheel = 0x38
	Hatswitch = 0x39
	CountedBuffer = 0x3A
	ByteCount = 0x3B
	MotionWakeup = 0x3C
	Start = 0x3D
	Select = 0x3E
	Vx = 0x40
	Vy = 0x41
	Vz = 0x42
	Vbrx = 0x43
	Vbry = 0x44
	Vbrz = 0x45
	Vno = 0x46
	FeatureNotification = 0x47
	ResolutionMultiplier = 0x48
	SystemControl = 0x80
	SystemPowerDown = 0x81
	SystemSleep = 0x82
	SystemWakeUp = 0x83
	SystemContextMenu = 0x84
	SystemMainMenu = 0x85
	SystemAppMenu = 0x86
	SystemMenuHelp = 0x87
	SystemMenuExit = 0x88
	SystemMenuSelect = 0x89
	SystemMenuRight = 0x8A
	SystemMenuLeft = 0x8B
	SystemMenuUp = 0x8C
	SystemMenuDown = 0x8D


class ButtonPage(IntEnum):
	"""The Button page numbers its usages: 0 is 'no button', then 1, 2, 3..."""

	NoButton = 0x00
	Button1 = 0x01
	Button2 = 0x02
	Button3 = 0x03


class Unit(IntEnum):
	"""Unit system, the low nibble of a Unit item."""

	None_ = 0x0
	SILinear = 0x1
	SIRotation = 0x2
	EnglishLinear = 0x3
	EnglishRotation = 0x4


#: Generic Desktop usages this project treats as an analogue axis.
AXES = (
	GenericDesktopPage.X, GenericDesktopPage.Y, GenericDesktopPage.Z,
	GenericDesktopPage.Rx, GenericDesktopPage.Ry, GenericDesktopPage.Rz,
	GenericDesktopPage.Slider, GenericDesktopPage.Dial, GenericDesktopPage.Wheel,
)

_SIZES = (0, 1, 2, 4)                 # bSize 0..3 means this many data bytes
_LONG_ITEM_PREFIX = 0xFE
_TAG_TYPE_MASK = 0xFC                 # prefix with bSize cleared
_TYPE_MASK = 0x0C

_TAG_ENUM = {0x00: MainItem, 0x04: GlobalItem, 0x08: LocalItem}

#: Usages the parser resolves to a page-specific enum. Anything else is left
#: as the integer the descriptor carried.
_PAGE_ENUM = {UsagePage.GenericDesktopPage: GenericDesktopPage}


def _signed(value: int, size: int) -> int:
	"""Interpret `size` bytes of little-endian data as two's complement."""
	if size and value >= 1 << (size * 8 - 1):
		value -= 1 << (size * 8)
	return value


def parse_items(data: bytes):
	"""Walk a report descriptor, yielding (tag, raw value, size) per item.

	`tag` is the prefix byte with bSize cleared, so it compares equal to the
	MainItem/GlobalItem/LocalItem members above. Long items are skipped, as
	the specification defines none.
	"""
	i, end = 0, len(data)
	while i < end:
		prefix = data[i]
		i += 1
		if prefix == _LONG_ITEM_PREFIX:
			if i + 1 >= end:
				break
			i += 2 + data[i]          # length byte, tag byte, then the data
			continue
		size = _SIZES[prefix & 0x03]
		if i + size > end:
			break                      # truncated descriptor: stop cleanly
		yield prefix & _TAG_TYPE_MASK, int.from_bytes(data[i:i + size], "little"), size
		i += size


def parse_report_descriptor(data: bytes, flat_list: bool = False):
	"""Parse a report descriptor into (tag, value) pairs.

	Values are decoded per item: logical and physical bounds are signed, a
	usage is resolved against the usage page in force where this project has
	an enum for it, and the data bits of an Input, Output or Feature item are
	reduced to ItemType.Data or ItemType.Constant.

	`flat_list` is accepted for compatibility with the parser this replaces;
	the sequence is flat either way.
	"""
	page = None
	out = []
	for tag, value, size in parse_items(data):
		enum = _TAG_ENUM.get(tag & _TYPE_MASK)
		try:
			tag = enum(tag) if enum else tag
		except ValueError:
			continue                   # reserved tag: nothing to report

		if tag == GlobalItem.UsagePage:
			try:
				page = UsagePage(value)
			except ValueError:
				page = value
			value = page
		elif tag in (GlobalItem.LogicalMinimum, GlobalItem.LogicalMaximum,
		             GlobalItem.PhysicalMinimum, GlobalItem.PhysicalMaximum,
		             GlobalItem.UnitExponent):
			value = _signed(value, size)
		elif tag in (LocalItem.Usage, LocalItem.UsageMinimum, LocalItem.UsageMaximum):
			# A usage of more than two bytes carries its page in the high half.
			usage_page, usage = (value >> 16, value & 0xFFFF) if size == 4 else (page, value)
			resolved = _PAGE_ENUM.get(usage_page)
			if resolved is not None:
				try:
					value = resolved(usage)
				except ValueError:
					value = usage
			elif usage_page == UsagePage.ButtonPage:
				# Buttons are numbered rather than named, and the consumer
				# cares only that the field is a button at all.
				value = UsagePage.ButtonPage
			else:
				value = usage
		elif tag in (MainItem.Input, MainItem.Output, MainItem.Feature):
			value = ItemType.Constant if value & ItemType.Constant else ItemType.Data
		elif tag == MainItem.Collection:
			try:
				value = Collection(value)
			except ValueError:
				pass
		out.append((tag, value))
	return out
