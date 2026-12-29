# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The pictures that inputs and outputs are chosen on.

A `Picture` knows the areas of an SVG file, puts button images on it and colours
parts of it. A `PictureItem` shows one in the window.

Clean-room: written from `docs/controller-pictures.md`, with no reference to the
implementation in `scc_cc`.
"""

import math
import copy
import re
import xml.etree.ElementTree as ET
from collections.abc import Mapping
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import Property, QByteArray, QPointF, QRectF, Qt, Signal, Slot
from PySide6.QtGui import QImage, QPainter, QTransform
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickPaintedItem
from PySide6.QtSvg import QSvgRenderer

SVG = "{http://www.w3.org/2000/svg}"
SHAPES = {SVG + name for name in ("path", "rect", "circle", "ellipse", "polygon", "polyline", "line")}

#: Marks a shape behind a button image that is only lines, such as those of the
#: Steam Controller 2. Highlighting the lines themselves would hardly be seen.
BACKING = "backing"

#: The rectangle to show the position of each input in, from the middle to the
#: ends of its range.
POSITIONS = {
	"AREA_STICKTEST": "stick",
	"AREA_RSTICKTEST": "rstick",
	"AREA_LPADTEST": "pad_left",
	"AREA_RPADTEST": "pad_right",
	"AREA_DPADTEST": "dpad",
	"AREA_CPAD": "cpad",
}

#: Buttons whose area is not where the picture has room for them, with the
#: place to use. The images made for these pictures are drawn beside the areas.
PLACES = {
	("ds4", "BACK"): QRectF(125.7, 47.9, 15, 30),
	("ds4", "START"): QRectF(308.4, 48.0, 15, 30),
	("ds5", "BACK"): QRectF(119.3, 61.4, 20, 31),
	("ds5", "START"): QRectF(306.4, 62.1, 20, 31),
}


class Picture:
	"""An SVG file with areas, and images of buttons put on it."""

	def __init__(self, path: str | Path, images: Mapping[str, str | Path] | None = None) -> None:
		"""Read a picture. `images` has the file to show for each button.

		Raises `OSError` or `ValueError` if the picture cannot be read. A button
		image that cannot is left out.
		"""
		try:
			self._root = ET.parse(path).getroot()
			self.view_box = _view_box(self._root)
		except ET.ParseError as exc:
			raise ValueError(f"{path} is not an SVG file: {exc}") from exc
		parents = {child: parent for parent in self._root.iter() for child in parent}
		#: The name of each area, its rectangle and what turns that into
		#: coordinates of the view box, in the order of the file
		self.areas: list[tuple[str, QRectF, QTransform]] = []
		#: The same for the positions of sticks and pads, by input
		self.positions: dict[str, tuple[QRectF, QTransform]] = {}
		places: dict[str, QRectF] = {}
		scales: dict[str, float] = {}
		for element in self._root.iter(SVG + "rect"):
			rect = QRectF(*(float(element.get(k, 0)) for k in ("x", "y", "width", "height")))
			transform = _whole_transform(element, parents)
			if key := POSITIONS.get(element.get("id", "")):
				self.positions.setdefault(key, (rect, transform))
			name = area_name(element.get("id", ""))
			if not name:
				continue
			place = PLACES.get((Path(path).stem, name))
			if place:
				rect, transform = place, QTransform()
			self.areas.append((name, rect, transform))
			places.setdefault(name, transform.mapRect(rect))
			# Above 1 it makes up for images that are smaller than the area,
			# which fitting them already does
			scales[name] = min(1.0, float(element.get("scc-button-scale", 1)))

		drawing = _find(self._root, "controller")
		if drawing is None:
			drawing = self._root
		into_drawing = _whole_transform(drawing, parents).inverted()[0]
		for button, image in (images or {}).items():
			if button in places:
				group = _fitted_image(image, places[button], scales[button], into_drawing)
				if group is not None:
					group.set("id", button)
					drawing.append(group)

	def area_at(self, point: QPointF) -> str:
		"""The name of the area at a point of the view box, or nothing."""
		for name, rect, transform in self.areas:
			if rect.contains(transform.inverted()[0].map(point)):
				return name
		return ""

	def position(self, key: str, x: float, y: float, margin: float = 0) -> QPointF | None:
		"""The point of the view box for the position of an input, from -1 to 1 and up being positive.

		`margin` is how far it stays from the edges.
		"""
		if key not in self.positions:
			return None
		rect, transform = self.positions[key]
		centre = rect.center()
		across = max(0.0, rect.width() / 2 - margin / (math.hypot(transform.m11(), transform.m12()) or 1))
		down = max(0.0, rect.height() / 2 - margin / (math.hypot(transform.m21(), transform.m22()) or 1))
		return transform.map(QPointF(centre.x() + x * across, centre.y() - y * down))

	def silhouette(self, colour: str) -> bytes:
		"""Everything that the picture fills, in one colour, as SVG.

		Most pictures are black that is partly transparent, so they need something
		light behind them.
		"""
		root = copy.deepcopy(self._root)
		for element in root.iter():
			if element.get("class") == BACKING or (element.tag in SHAPES and _is_filled(element)):
				_set_style(element, colour)
		return ET.tostring(root)

	def svg(self, colours: Mapping[str, str] | None = None) -> bytes:
		"""The picture as SVG, with the elements of these names in another colour."""
		root = copy.deepcopy(self._root) if colours else self._root
		for name, colour in (colours or {}).items():
			element = _find(root, name)
			if element is not None:
				_colour(element, colour)
		return ET.tostring(root)


def area_name(element_id: str) -> str:
	"""The input or output that an `AREA_` rectangle is for, or nothing.

	What follows the name only makes the id unique. In `buttons.svg` the names
	themselves contain underscores, as in `AREA_ABS_Z_1` and `AREA_KEY_STOP`.
	"""
	if not element_id.startswith("AREA_"):
		return ""
	name, *rest = element_id.removeprefix("AREA_").split("_")
	if name in ("ABS", "KEY", "DPAD", "LSTICK", "RSTICK", "MOUSE") and rest and rest[0].isalpha():
		name += "_" + rest[0]
	return "" if name.endswith("TEST") else name


def _find(root: ET.Element, element_id: str) -> ET.Element | None:
	return next((e for e in root.iter() if e.get("id") == element_id), None)


def _view_box(root: ET.Element) -> QRectF:
	text = root.get("viewBox") or f"0 0 {root.get('width')} {root.get('height')}"
	try:
		x, y, width, height = (float(n) for n in re.split(r"[\s,]+", text.strip()))
	except ValueError as exc:
		raise ValueError(f"no size in the picture: {text!r}") from exc
	if width <= 0 or height <= 0:
		raise ValueError(f"the picture has no size: {text!r}")
	return QRectF(x, y, width, height)


def _transform(text: str) -> QTransform:
	"""Read a `transform` attribute. The first in the list is applied last."""
	result = QTransform()
	for name, arguments in re.findall(r"(\w+)\s*\(([^)]*)\)", text):
		n = [float(a) for a in re.split(r"[\s,]+", arguments.strip())]
		step = QTransform()
		if name == "matrix":
			step = QTransform(*n)
		elif name == "translate":
			step.translate(n[0], n[1] if len(n) > 1 else 0)
		elif name == "scale":
			step.scale(n[0], n[-1])
		elif name == "rotate":
			centre = n[1:] or [0, 0]
			step.translate(*centre).rotate(n[0]).translate(-centre[0], -centre[1])
		else:
			raise ValueError(f"cannot read the transform {name}")
		result = step * result
	return result


def _whole_transform(element: ET.Element | None, parents: Mapping[ET.Element, ET.Element]) -> QTransform:
	"""What turns coordinates inside an element into those of the view box."""
	result = QTransform()
	while element is not None:
		result = result * _transform(element.get("transform", ""))
		element = parents.get(element)
	return result


def _fitted_image(path: str | Path, place: QRectF, scale: float, into_drawing: QTransform) -> ET.Element | None:
	"""A button image as a group, centred in a place and as large as it allows."""
	try:
		stamp = Path(path).stat().st_mtime_ns
		contents, bounds, is_outline = _button_image(str(path), stamp)
	except (OSError, ValueError, ET.ParseError):
		return None
	scale *= min(place.width() / bounds.width(), place.height() / bounds.height())
	transform = QTransform()
	transform.translate(place.center().x(), place.center().y())
	transform.scale(scale, scale)
	transform.translate(-bounds.center().x(), -bounds.center().y())
	transform = transform * into_drawing
	numbers = (transform.m11(), transform.m12(), transform.m21(), transform.m22(), transform.dx(), transform.dy())
	group = ET.Element(SVG + "g", {"transform": f"matrix({','.join(f'{n:.6f}' for n in numbers)})"})
	if is_outline:
		x, y, width, height = bounds.getRect()
		values = {"x": x, "y": y, "width": width, "height": height, "rx": min(width, height) / 2}
		backing = {k: str(v) for k, v in values.items()} | {"class": BACKING, "style": "fill:none"}
		ET.SubElement(group, SVG + "rect", backing)
	group.extend(copy.deepcopy(contents))
	return group


@lru_cache(maxsize=128)
def _button_image(path: str, _stamp: int) -> tuple[list[ET.Element], QRectF, bool]:
	"""The contents of a button image, the rectangle they cover, and if they are only lines.

	The rectangle is measured on the drawn image. The size in the file is that of its
	page, which some images leave partly empty and others go beyond.
	"""
	button = _find(ET.parse(path).getroot(), "button")
	if button is None:
		raise ValueError("no button in the image")
	contents = list(button)
	page, pixels = 200, 800  # in the units of the image, and how finely to look
	root = ET.Element(SVG + "svg", {"viewBox": f"{-page / 4} {-page / 4} {page} {page}"})
	root.extend(contents)
	image = QImage(pixels, pixels, QImage.Format.Format_Alpha8)
	image.fill(0)
	painter = QPainter(image)
	QSvgRenderer(QByteArray(ET.tostring(root))).render(painter, QRectF(0, 0, pixels, pixels))
	painter.end()
	data, line = bytes(image.constBits()), image.bytesPerLine()
	rows = [(y, data[y * line : y * line + pixels]) for y in range(pixels)]
	rows = [(y, row) for y, row in rows if any(row)]
	if not rows:
		raise ValueError("the image is empty")
	left = min(pixels - len(row.lstrip(b"\0")) for _, row in rows)
	right = max(len(row.rstrip(b"\0")) for _, row in rows)
	top, bottom = rows[0][0], rows[-1][0] + 1
	covered = sum(len(row) - row.count(0) for _, row in rows) / ((right - left) * (bottom - top))
	unit = page / pixels
	bounds = QRectF(left * unit - page / 4, top * unit - page / 4, (right - left) * unit, (bottom - top) * unit)
	return contents, bounds, covered < 0.45


def _colour(element: ET.Element, colour: str) -> None:
	if element.tag in SHAPES:
		_set_style(element, colour)
		return
	if len(element) and element[0].get("class") == BACKING:
		_set_style(element[0], colour)
		return
	for part in element.iter():
		if (part.tag in SHAPES or part.tag == SVG + "text") and "fill" in _style(part):
			_set_style(part, colour)


def _style(element: ET.Element) -> dict[str, str]:
	pairs = (item.partition(":") for item in element.get("style", "").split(";"))
	return {key.strip(): value.strip() for key, _, value in pairs if key.strip()}


def _is_filled(element: ET.Element) -> bool:
	"""Whether it has a fill that can be seen. Some parts are only shown when highlighted."""
	style = {**element.attrib, **_style(element)}
	return style.get("fill") != "none" and all(style.get(k) not in ("0", "0.0") for k in ("opacity", "fill-opacity"))


def _set_style(element: ET.Element, colour: str) -> None:
	style = _style(element) | {"fill": colour, "opacity": "1", "fill-opacity": "1"}
	element.set("style", ";".join(f"{key}:{value}" for key, value in style.items()))


class PictureItem(QQuickPaintedItem):
	"""A picture in the window, as large as fits and in the middle."""

	sourceChanged = Signal()
	coloursChanged = Signal()

	def __init__(self, parent=None) -> None:
		super().__init__(parent)
		self.setAntialiasing(True)
		self._path = ""
		self._images: dict[str, str] = {}
		self._colours: dict[str, str] = {}
		self._face = ""
		self.picture: Picture | None = None
		self._renderer: QSvgRenderer | None = None
		self._behind: QSvgRenderer | None = None

	@Property(str, notify=sourceChanged)
	def path(self) -> str:
		"""The SVG file, or nothing."""
		return self._path

	@path.setter
	def path(self, path: str) -> None:
		if path != self._path:
			self._path = path
			self._load()

	@Property("QVariantMap", notify=sourceChanged)
	def images(self) -> dict[str, str]:
		"""The file with the image of each button."""
		return self._images

	@images.setter
	def images(self, images: dict[str, str]) -> None:
		if images != self._images:
			self._images = dict(images)
			self._load()

	@Property("QVariantMap", notify=coloursChanged)
	def colours(self) -> dict[str, str]:
		"""The colour of each element to highlight."""
		return self._colours

	@colours.setter
	def colours(self, colours: dict[str, str]) -> None:
		if colours != self._colours:
			self._colours = dict(colours)
			self._draw()
			self.coloursChanged.emit()

	@Property(str, notify=coloursChanged)
	def face(self) -> str:
		"""The colour behind the picture, only where the controller is, or nothing."""
		return self._face

	@face.setter
	def face(self, colour: str) -> None:
		if colour != self._face:
			self._face = colour
			self._draw_behind()
			self.coloursChanged.emit()

	@Property(bool, notify=sourceChanged)
	def loaded(self) -> bool:
		"""Whether there is a picture to show."""
		return self.picture is not None

	@Property(float, notify=sourceChanged)
	def aspect(self) -> float:
		"""The width of the picture divided by its height."""
		return self.picture.view_box.width() / self.picture.view_box.height() if self.picture else 1.3

	def _load(self) -> None:
		try:
			self.picture = Picture(self._path, self._images) if self._path else None
		except (OSError, ValueError):
			self.picture = None
		self._draw_behind()
		self._draw()
		self.sourceChanged.emit()

	def _draw_behind(self) -> None:
		drawn = self.picture is not None and self._face
		self._behind = QSvgRenderer(QByteArray(self.picture.silhouette(self._face))) if drawn else None
		self.update()

	def _draw(self) -> None:
		if self.picture is None:
			self._renderer = None
		else:
			self._renderer = QSvgRenderer(QByteArray(self.picture.svg(self._colours)))
		self.update()

	def shown_rect(self) -> QRectF:
		"""The part of the item that the picture covers."""
		if self.picture is None:
			return QRectF()
		size = self.picture.view_box.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
		return QRectF(
			(self.width() - size.width()) / 2, (self.height() - size.height()) / 2, size.width(), size.height()
		)

	@Slot(float, float, result=str)
	def areaAt(self, x: float, y: float) -> str:
		"""The name of the area at a point of the item, or nothing."""
		shown = self.shown_rect()
		if self.picture is None or shown.isEmpty():
			return ""
		box = self.picture.view_box
		scale = box.width() / shown.width()
		return self.picture.area_at(QPointF(box.x() + (x - shown.x()) * scale, box.y() + (y - shown.y()) * scale))

	@Slot(str, "QVariantList", float, result=QPointF)
	def pointOf(self, key: str, position: list[float], radius: float) -> QPointF:
		"""The middle of a ball for the position of an input. Far outside if it has none."""
		nowhere = QPointF(-1000, -1000)
		if self.picture is None or len(position) != 2 or self.width() <= 0 or self.height() <= 0:
			return nowhere
		shown, box = self.shown_rect(), self.picture.view_box
		scale = shown.width() / box.width()
		point = self.picture.position(key, *position, margin=radius / scale)
		if point is None:
			return nowhere
		return QPointF(shown.x() + (point.x() - box.x()) * scale, shown.y() + (point.y() - box.y()) * scale)

	def paint(self, painter: QPainter) -> None:
		for renderer in (self._behind, self._renderer):
			if renderer:
				renderer.render(painter, self.shown_rect())


def register() -> None:
	"""Make `PictureItem` known to the QML files, as `Picture` from `sccqt`."""
	qmlRegisterType(PictureItem, "sccqt", 1, 0, "Picture")
