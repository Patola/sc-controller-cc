"""Settings and pictures of the GTK interface that did not do what they showed."""
import copy
import glob
import json
import os
import re
import xml.etree.ElementTree as ET
from types import SimpleNamespace

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
needs_display = pytest.mark.skipif(
	not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"),
	reason="needs a display; try xvfb-run",
)


# ---- autoswitcher rules

@pytest.mark.parametrize("rule", [
	{"title": "Fire"}, {"exact_title": "Firefox"}, {"regexp": "F.*x"}, {"wm_class": "firefox"},
])
def test_every_kind_of_rule_works_alone(rule):
	autoswitcher = pytest.importorskip("scc_cc.x11.autoswitcher", exc_type=ImportError)
	condition = autoswitcher.Condition.parse(rule)
	assert condition.matches("Firefox", ("Navigator", "firefox"))
	assert not condition.matches("Kate", ("kate", "kate"))


def test_an_empty_rule_matches_nothing():
	autoswitcher = pytest.importorskip("scc_cc.x11.autoswitcher", exc_type=ImportError)
	assert not autoswitcher.Condition().matches("Firefox", ("Navigator", "firefox"))


# ---- OSD colours and style

class Widget:
	sensitive, color = True, None

	def set_sensitive(self, value):
		self.sensitive = value

	def get_color(self):
		return self.color


@pytest.fixture
def settings(monkeypatch):
	import gi
	gi.require_version("Gdk", "3.0")
	gi.require_version("Gtk", "3.0")
	try:
		from scc_cc.config import Config
		from scc_cc.gui import global_settings
	except (ImportError, OSError) as e:
		pytest.skip("settings window unavailable: %s" % (e,))
	monkeypatch.setattr(global_settings, "get_share_path", lambda: ROOT)

	with open(os.path.join(ROOT, "glade", "global_settings.glade")) as f:
		ids = set(re.findall(r'id="((?:cb|lbl)\w+)"', f.read()))
	config = copy.deepcopy(Config.DEFAULTS)
	widgets = {i: Widget() for i in ids}
	window = SimpleNamespace(
		app=SimpleNamespace(config=config, saved=0), builder=SimpleNamespace(get_object=widgets.get),
		widgets=widgets, set_cb=lambda *a: True, _recursing=False,
	)

	def save():
		window.app.saved += 1

	window.app.save_config = save
	window.change_style = lambda name: global_settings.GlobalSettings.on_cbOSDStyle_changed(window, SimpleNamespace(
		get_active_iter=lambda: None, get_model=lambda: SimpleNamespace(get_value=lambda *a: name)))
	window.set_colors = lambda: global_settings.GlobalSettings.on_osd_color_set(window)
	return window


@needs_display
def test_every_colour_is_saved_as_chosen(settings):
	from gi.repository import Gdk
	for value in range(256):
		text = "%02x%02x%02x" % (value, 255 - value, 0x80)
		for w in settings.widgets.values():
			w.color = Gdk.Color.parse("#" + text)[1]
		settings.set_colors()
		assert settings.app.config["osd_colors"]["background"] == text
		assert settings.app.config["osk_colors"]["text"] == text


@needs_display
def test_the_style_is_saved_and_unused_colours_are_greyed_out(settings):
	settings.change_style("Reloaded.gtkstyle.css")
	assert (settings.app.config["osd_style"], settings.app.saved) == ("Reloaded.gtkstyle.css", 1)
	assert settings.widgets["cbbackground"].sensitive and settings.widgets["cbosk_text"].sensitive
	assert not settings.widgets["cbborder"].sensitive and not settings.widgets["cbosk_button2"].sensitive
	settings.change_style("Classic.gtkstyle.css")
	assert all(w.sensitive for w in settings.widgets.values())


@needs_display
def test_loading_the_window_does_not_save(settings):
	settings._recursing = True
	settings.change_style("Reloaded.gtkstyle.css")
	assert settings.app.saved == 0
	assert not settings.widgets["cbborder"].sensitive


@pytest.mark.parametrize("path", glob.glob(os.path.join(ROOT, "osd-styles", "*.gtkstyle.css")), ids=os.path.basename)
def test_styles_declare_the_colours_they_use(path):
	with open(path) as f:
		text = f.read()
	declared = set(text.split("\n")[0].split(":", 1)[1].strip(" */").split())
	assert "all" in declared or set(re.findall(r"%\((\w+)", text)) <= declared


# ---- pictures

@needs_display
@pytest.mark.parametrize("controller", ["sc2.config.json", "deck.config.json", "sc-config.json"])
@pytest.mark.parametrize("images", ["ds4-config", "x360-config"])
def test_choosing_button_images_changes_only_the_images(controller, images):
	import gi
	gi.require_version("Gdk", "3.0")
	gi.require_version("Gtk", "3.0")
	gi.require_version("Rsvg", "2.0")
	try:
		from scc_cc.gui.controller_image import ControllerImage
	except (ImportError, OSError) as e:
		pytest.skip("controller picture unavailable: %s" % (e,))
	image = ControllerImage(SimpleNamespace(imagepath=os.path.join(ROOT, "images")))
	with open(os.path.join(ROOT, "images", controller)) as f:
		image.use_config(json.load(f))
	before = copy.deepcopy(image.get_config())
	image.override_buttons(images)
	after = image.get_config()
	assert after["gui"]["buttons"][0] == {"ds4-config": "CROSS", "x360-config": "A"}[images]
	assert after["gui"]["buttons"][14:] == before["gui"]["buttons"][14:]
	assert (after["buttons"], after["axes"]) == (before["buttons"], before["axes"])
	image.undo_override()
	assert image.get_config() == before


def test_the_pads_of_the_deck_do_not_cover_its_buttons():
	tree = ET.parse(os.path.join(ROOT, "images", "controller-images", "deck.svg")).getroot()
	areas = []

	def walk(element, x, y):
		m = re.fullmatch(r"translate\(([-\d.]+)[ ,]*([-\d.]+)?\)", element.get("transform", "translate(0)"))
		if m:  # groups with areas are only moved
			x, y = x + float(m.group(1)), y + float(m.group(2) or 0)
		if element.get("id", "").startswith("AREA_"):
			left, top = x + float(element.get("x")), y + float(element.get("y"))
			areas.append((element.get("id").split("_")[1], left, top,
				left + float(element.get("width")), top + float(element.get("height"))))
		for child in element:
			walk(child, x, y)

	walk(tree, 0, 0)
	for pad, button in (("LPAD", "C"), ("RPAD", "DOTS")):
		(b,) = [a for a in areas if a[0] == button]
		pads = [a for a in areas if a[0] == pad]
		assert len(pads) == 4
		for p in pads:
			assert p[3] < b[1] or p[1] > b[3] or p[4] < b[2] or p[2] > b[4], (p, b)


def test_no_picture_has_an_empty_shape():
	"""Qt reported "Invalid path data" for them every time it drew the picture."""
	empty = [
		(os.path.relpath(path, ROOT), shape.get("id"))
		for path in glob.glob(os.path.join(ROOT, "images", "**", "*.svg"), recursive=True)
		for shape in ET.parse(path).iter("{http://www.w3.org/2000/svg}path")
		if not shape.get("d", "").strip()
	]
	assert empty == []


@pytest.mark.parametrize("folder", ["controller-images", "binding-display"])
@pytest.mark.parametrize("controller", ["ds4", "ds5"])
def test_the_left_stick_is_in_the_middle_of_its_ring(folder, controller):
	"""It was drawn too far up and to the right on the DS4."""
	root = ET.parse(os.path.join(ROOT, "images", folder, controller + ".svg")).getroot()
	stick, cap = (root.find(f".//*[@id='{name}']") for name in ("STICK", "STICKPRESS"))
	# The outline of the ring starts at its rightmost point
	right, middle, radius = (float(n) for n in re.findall(r"-?[\d.]+", stick.get("d"))[:3])
	assert float(cap.get("cx")) == pytest.approx(right - radius, abs=1)
	assert float(cap.get("cy")) == pytest.approx(middle, abs=1)


@pytest.mark.parametrize("press, touch, area", [
	("STICKPRESS", "LSTICKTOUCH", "AREA_STICKTEST"), ("RSTICKPRESS", "RSTICKTOUCH", "AREA_RSTICKTEST"),
])
def test_the_sticks_of_the_sc2_are_in_the_middle_of_their_areas(press, touch, area):
	"""They were drawn above it, so the mark for the position was not in the
	middle of a stick at rest."""
	root = ET.parse(os.path.join(ROOT, "images/controller-images/sc2.svg")).getroot()
	group = next(g for g in root if any(c.get("id") == press for c in g))
	scale = float(re.fullmatch(r"scale\(([\d.]+)\)", group.get("transform"))[1])
	area = root.find(f".//*[@id='{area}']")
	for name in (press, touch):
		stick = group.find(f"*[@id='{name}']")
		for centre, start, size in (("cx", "x", "width"), ("cy", "y", "height")):
			middle = float(area.get(start)) + float(area.get(size)) / 2
			assert float(stick.get(centre)) * scale == pytest.approx(middle, abs=0.2)


@pytest.mark.parametrize("stick", ["STICK", "RSTICK"])
def test_the_sticks_of_the_sc2_are_drawn_alike_everywhere(stick):
	"""tools/gen_sc2_image.py makes the icon, but leaves the pictures alone
	because they hold changes made by hand."""
	icon = ET.parse(os.path.join(ROOT, "images/sc2", stick + ".svg")).getroot()[0].get("d")
	for folder in ("controller-images", "binding-display"):
		root = ET.parse(os.path.join(ROOT, "images", folder, "sc2.svg")).getroot()
		assert root.find(f".//*[@id='{stick}']").get("d") == icon
