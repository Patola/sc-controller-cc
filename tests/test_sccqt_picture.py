# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The pictures of the Qt interface: areas, transforms, highlights and button images.

Written from `docs/controller-pictures.md`, without reference to `scc_cc`.
"""

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

for module in ("QtNetwork", "QtQml", "QtQuick", "QtSvg"):
	pytest.importorskip(f"PySide6.{module}", exc_type=ImportError)

from PySide6.QtCore import QByteArray, QPointF, QRectF
from PySide6.QtGui import QImage, QPainter, qAlpha, qBlue, qGreen, qRed
from PySide6.QtSvg import QSvgRenderer
from sccqt_helpers import app  # noqa: F401  drawing needs the application

from sccqt.editing import OUTPUTS
from sccqt.looks import ON_PICTURE
from sccqt.picture import PLACES, Picture, PictureItem, area_name

IMAGES = Path(__file__).parent.parent / "images"
PICTURES = sorted(p.stem for p in (IMAGES / "controller-images").glob("*.svg"))
PS_AREAS = "A B X Y BACK START C LT RT LB RB STICK LPAD RPAD CPAD"
#: From the table in the document. `snes` has other names for its triggers.
AREAS = {
	"sc": "A B X Y BACK START C LT RT LB RB STICK LPAD RPAD",
	"sc2": "A B X Y BACK START C LT RT LB RB STICK RSTICK LPAD RPAD DPAD DOTS LGRIPTOUCH RGRIPTOUCH",
	"deck": "A B X Y BACK START C LT RT LB RB STICK RSTICK LPAD RPAD DPAD DOTS",
	"ds4": PS_AREAS,
	"ds5": PS_AREAS,
	"psx": "A B X Y BACK START C LT RT LB RB STICK LPAD RPAD",
	"remotepad": "A B X Y BACK START C LT RT LB RB STICK LPAD RPAD",
	"x360": "A B X Y BACK START C LT RT LB RB STICK LPAD RPAD",
	"ps1": "A B X Y BACK START C LT RT LB RB STICK",
	"snes": "A B X Y BACK START C LTRIG RTRIG STICK",
}
OWN = {
	json.loads(f.read_text())["gui"]["background"]: json.loads(f.read_text())["gui"]["buttons"]
	for f in (*IMAGES.glob("*config.json"), IMAGES / "remotepad.json")
}
GROUPS = {g["key"]: g["buttons"] for g in json.loads((IMAGES / "button-images/groups.json").read_text())}
#: Images by position: the groups to choose from, and those made for one controller
SETS = GROUPS | {f"for {name}": images for name, images in OWN.items()}
POSITIONS = ("A", "B", "X", "Y", "BACK", "C", "START", *[""] * 9, "DOTS")


def picture_path(name):
	return IMAGES / f"controller-images/{name}.svg"


def images_of(names):
	found = {b: IMAGES / f"button-images/{n}.svg" for b, n in zip(POSITIONS, names, strict=False) if b}
	return {b: p for b, p in found.items() if p.exists()}


def draw(svg, box, scale=2):
	image = QImage(int(box.width() * scale), int(box.height() * scale), QImage.Format.Format_ARGB32)
	image.fill(0)
	painter = QPainter(image)
	QSvgRenderer(QByteArray(svg)).render(painter, QRectF(image.rect()))
	painter.end()
	return image


def test_there_are_ten_pictures():
	assert PICTURES == sorted(AREAS)


@pytest.mark.parametrize("name", PICTURES)
def test_areas(name):
	picture = Picture(picture_path(name))
	assert {area for area, _, _ in picture.areas} == set(AREAS[name].split())
	for area, rect, transform in picture.areas:
		centre = transform.map(rect.center())
		assert picture.view_box.contains(centre), area
		found = picture.area_at(centre)
		if found != area:  # they overlap, and the first in the file counts
			order = [a for a, _, _ in picture.areas]
			assert order.index(found) < order.index(area)


@pytest.mark.parametrize("name", PICTURES)
def test_transforms_are_those_of_qt(name):
	"""Qt works them out too. This compares every area with what it says."""
	path = picture_path(name)
	picture, renderer = Picture(path), QSvgRenderer(str(path))
	ids = [e.get("id", "") for e in ET.parse(path).iter() if e.tag.endswith("}rect")]
	ids = [i for i in ids if area_name(i)]
	assert len(ids) == len(picture.areas)
	for element_id, (area, rect, transform) in zip(ids, picture.areas, strict=True):
		if (name, area) in PLACES or ids.count(element_id) > 1:
			continue
		wanted = renderer.transformForElement(element_id).mapRect(renderer.boundsOnElement(element_id))
		found = transform.mapRect(rect)
		assert abs(wanted.center().x() - found.center().x()) < 0.6, element_id
		assert abs(wanted.center().y() - found.center().y()) < 0.6, element_id


def test_what_the_name_of_an_area_is():
	names = {
		"AREA_A": "A", "AREA_LPAD_1": "LPAD", "AREA_LPAD_1-5": "LPAD", "AREA_LPADTEST": "", "AREA_ABS_RZ_3": "ABS_RZ",
		"AREA_KEY_STOP": "KEY_STOP", "AREA_DPAD_UP": "DPAD_UP", "AREA_MOUSE1": "MOUSE1", "AREA_DPAD_2": "DPAD", "B": "",
	}  # fmt: skip
	assert {i: area_name(i) for i in names} == names


@pytest.mark.parametrize("name", PICTURES)
@pytest.mark.parametrize("images", SETS)
def test_button_images_fit(name, images, tmp_path):
	"""Any image is in the middle of its place and as large as that allows."""
	# Without the drawing, since a dark image on a dark line cannot be measured
	tree = ET.parse(picture_path(name))
	for parent in list(tree.iter()):
		for child in list(parent):
			if not any(e.get("id", "").startswith("AREA_") or e.get("id") == "controller" for e in child.iter()):
				parent.remove(child)
	path = tmp_path / f"{name}.svg"
	tree.write(path)
	without, scale = Picture(path), 3
	before = draw(without.svg(), without.view_box, scale)
	for button, image in images_of(SETS[images]).items():
		area = next(((r, t) for a, r, t in without.areas if a == button), None)
		if area is None:
			continue
		picture = Picture(path, {button: image})  # alone, to measure only this one
		after = draw(picture.svg(), picture.view_box, scale)
		place = area[1].mapRect(area[0])
		shown = changed(before, after, place.adjusted(-3, -3, 3, 3), picture.view_box, scale)
		assert abs(shown.center().x() - place.center().x()) < 1, button
		assert abs(shown.center().y() - place.center().y()) < 1, button
		fills = max(shown.width() / place.width(), shown.height() / place.height())
		smaller = button == "C" and name in ("ds4", "ds5", "psx", "remotepad")  # `scc-button-scale` is 0.8
		assert (0.72 if smaller else 0.9) < fills < (0.86 if smaller else 1.06), button


def changed(before, after, part, box, scale):
	"""The rectangle in which two drawings differ, in the units of the picture."""

	def differ(x, y):
		a, b = before.pixel(x, y), after.pixel(x, y)
		return any(abs(channel(a) - channel(b)) > 6 for channel in (qRed, qGreen, qBlue, qAlpha))

	left, top = int((part.x() - box.x()) * scale), int((part.y() - box.y()) * scale)
	right, bottom = int((part.right() - box.x()) * scale), int((part.bottom() - box.y()) * scale)
	points = [
		(x, y)
		for x in range(max(0, left), min(before.width(), right))
		for y in range(max(0, top), min(before.height(), bottom))
		if differ(x, y)
	]
	xs, ys = [x for x, _ in points], [y for _, y in points]
	return QRectF(
		min(xs) / scale + box.x(), min(ys) / scale + box.y(),
		(max(xs) + 1 - min(xs)) / scale, (max(ys) + 1 - min(ys)) / scale,
	)  # fmt: skip


@pytest.mark.parametrize("name", PICTURES)
def test_highlights(name):
	"""Highlighting a button or an input shows, unless the picture has no element for it."""
	picture = Picture(picture_path(name), images_of(SETS["for " + name] if "for " + name in SETS else SETS["sc"]))
	plain = picture.svg()
	assert picture.svg({"NOT_THERE": "#0000ff"}) == plain
	nothing = {
		"remotepad": {"LT", "RT", "LB", "RB", "STICK", "LPAD", "RPAD"},
		"ps1": {"STICK"},
		"snes": {"LTRIG", "RTRIG"},  # the interface uses LT and RT
	}.get(name, set())
	if name == "snes":
		assert b"#0000ff" in picture.svg({"LT": "#0000ff"})
	for area in {a for a, _, _ in picture.areas}:
		has_image = area not in ON_PICTURE or area in images_of(SETS.get("for " + name, SETS["sc"]))
		coloured = picture.svg({area: "#0000ff"})
		assert (b"#0000ff" in coloured) == (area not in nothing and has_image), area
	assert picture.svg() == plain  # nothing stays highlighted


@pytest.mark.parametrize(
	("name", "hidden"), [("sc2", "LGRIP"), ("sc2", "LSTICKTOUCH"), ("deck", "RGRIP2"), ("sc", "LGRIP")]
)
def test_hidden_parts_appear_when_highlighted(name, hidden):
	picture = Picture(picture_path(name))
	assert draw(picture.svg({hidden: "#0000ff"}), picture.view_box) != draw(picture.svg(), picture.view_box)


def test_line_images_are_highlighted_behind_the_lines():
	picture = Picture(picture_path("sc2"), images_of(SETS["for sc2"]))
	rect, transform = next((r, t) for a, r, t in picture.areas if a == "Y")
	place = transform.mapRect(rect)
	image = draw(picture.svg({"Y": "#0000ff"}), picture.view_box, 4)
	x, y = place.x() + place.width() * 0.3 - picture.view_box.x(), place.center().y() - picture.view_box.y()
	assert image.pixelColor(int(x * 4), int(y * 4)).name() == "#0000ff"


def test_outputs_can_be_chosen_on_their_picture():
	picture = Picture(IMAGES / "buttons.svg")
	areas = {a for a, _, _ in picture.areas}
	assert set(OUTPUTS) <= areas
	for output in OUTPUTS:
		assert b"#0000ff" in picture.svg({output: "#0000ff"}), output


@pytest.mark.parametrize("name", PICTURES)
@pytest.mark.parametrize("size", [(300, 700), (900, 200), (437, 333)])
def test_areas_after_resizing(name, size):
	"""A point on the item is the same point of the picture at any size."""
	item = PictureItem()
	item.path = str(picture_path(name))
	item.setSize(QRectF(0, 0, *size).size())
	shown, box = item.shown_rect(), item.picture.view_box
	assert abs(shown.width() / shown.height() - box.width() / box.height()) < 0.001
	assert abs(shown.center().x() - size[0] / 2) < 0.001 and abs(shown.center().y() - size[1] / 2) < 0.001
	assert abs(shown.width() - size[0]) < 0.001 or abs(shown.height() - size[1]) < 0.001
	for _, rect, transform in item.picture.areas:
		point = transform.map(rect.center())
		x = shown.x() + (point.x() - box.x()) / box.width() * shown.width()
		y = shown.y() + (point.y() - box.y()) / box.height() * shown.height()
		assert item.areaAt(x, y) == item.picture.area_at(point) != ""
	assert item.areaAt(-5, -5) == ""
	# What is drawn is in the same place: compare with the whole picture
	image = QImage(*size, QImage.Format.Format_ARGB32)
	image.fill(0)
	painter = QPainter(image)
	item.paint(painter)
	painter.end()
	outside = QPointF(shown.x() - 3, shown.y() - 3)
	if outside.x() > 0 or outside.y() > 0:
		assert qAlpha(image.pixel(max(0, int(outside.x())), max(0, int(outside.y())))) == 0


def test_a_picture_that_cannot_be_read(tmp_path):
	item = PictureItem()
	for text in (None, "<svg", "<svg xmlns='http://www.w3.org/2000/svg'/>", "<svg viewBox='0 0 0 0'/>"):
		path = tmp_path / "bad.svg"
		if text is not None:
			path.write_text(text)
		item.path = ""
		item.path = str(path)
		assert not item.loaded
		assert item.areaAt(1, 1) == ""
	# A button image that cannot be read is left out
	picture = Picture(picture_path("sc"), {"A": tmp_path / "none.svg", "B": path})
	assert picture.svg() == Picture(picture_path("sc")).svg()


@pytest.mark.parametrize("name", ["sc", "sc2", "ds5", "deck"])
def test_silhouette_covers_the_controller_and_nothing_else(name):
	picture = Picture(picture_path(name))
	shape = draw(picture.silhouette("#0000ff"), picture.view_box)
	drawn = draw(picture.svg(), picture.view_box)
	corners = [(0, 0), (shape.width() - 1, shape.height() - 1)]
	assert all(shape.pixelColor(*c).alpha() == drawn.pixelColor(*c).alpha() == 0 for c in corners)
	seen = [(x, y) for x in range(0, shape.width(), 5) for y in range(0, shape.height(), 5)]
	extra = [p for p in seen if shape.pixelColor(*p).alpha() > 200 and drawn.pixelColor(*p).alpha() == 0]
	assert not extra  # nothing that the picture hides
	covered = [p for p in seen if shape.pixelColor(*p).alpha() > 200]
	assert len(covered) > len(seen) / 4
