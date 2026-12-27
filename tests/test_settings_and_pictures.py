"""Settings and pictures of the GTK interface that did not do what they showed."""
import copy
import os
import re
from types import SimpleNamespace

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
needs_display = pytest.mark.skipif(
	not os.environ.get("DISPLAY") and not os.environ.get("WAYLAND_DISPLAY"),
	reason="needs a display; try xvfb-run",
)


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
