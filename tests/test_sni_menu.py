"""The GTK -> DBusMenu translation behind the StatusNotifierItem tray backend.

Needs no bus: build_dbusmenu() only builds the model. The protocol side lives
in scc_cc/gui/sni.py and is exercised against a real StatusNotifierWatcher by
hand, which cannot run in CI.
"""
import pytest

gi = pytest.importorskip("gi")
# libdbusmenu-glib is a runtime dependency of the tray, not of the daemon, so a
# lean build environment may not have it. A skip, not a failure.
try:
	gi.require_version("Dbusmenu", "0.4")
	from gi.repository import Dbusmenu
except (ImportError, ValueError):
	pytest.skip("libdbusmenu-glib unavailable", allow_module_level=True)

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk  # noqa: E402

from scc_cc.gui.statusicon import build_dbusmenu  # noqa: E402


def _tray_menu():
	b = Gtk.Builder()
	b.add_objects_from_file("glade/app.glade", ["mnuTray"])
	return b.get_object("mnuTray")


def _labels(root):
	return [c.property_get(Dbusmenu.MENUITEM_PROP_LABEL) for c in root.get_children()]


def test_tray_menu_translates_every_item():
	root, keepalive = build_dbusmenu(_tray_menu())
	assert len(root.get_children()) == len(_tray_menu().get_children())
	assert keepalive, "keepalive must hold the items; the menu goes stale without it"
	assert "Quit" in _labels(root)


def test_separator_keeps_its_type():
	root, _ = build_dbusmenu(_tray_menu())
	types = [c.property_get(Dbusmenu.MENUITEM_PROP_TYPE) for c in root.get_children()]
	assert Dbusmenu.CLIENT_TYPES_SEPARATOR in types


def test_check_item_is_a_checkmark_and_follows_the_widget():
	menu = _tray_menu()
	check = next(c for c in menu.get_children() if isinstance(c, Gtk.CheckMenuItem))
	check.set_active(False)
	root, _keepalive = build_dbusmenu(menu)
	mi = next(c for c in root.get_children()
	          if c.property_get(Dbusmenu.MENUITEM_PROP_TOGGLE_TYPE) == Dbusmenu.MENUITEM_TOGGLE_CHECK)
	assert mi.property_get_int(Dbusmenu.MENUITEM_PROP_TOGGLE_STATE) == Dbusmenu.MENUITEM_TOGGLE_STATE_UNCHECKED

	# flipped from the main window, the tray entry must follow
	check.set_active(True)
	assert mi.property_get_int(Dbusmenu.MENUITEM_PROP_TOGGLE_STATE) == Dbusmenu.MENUITEM_TOGGLE_STATE_CHECKED


def test_activating_the_dbusmenu_entry_activates_the_gtk_item():
	menu = _tray_menu()
	quit_item = next(c for c in menu.get_children()
	                 if (c.get_label() or "") == "Quit")
	fired = []
	quit_item.connect("activate", lambda *a: fired.append(True))
	root, _keepalive = build_dbusmenu(menu)
	mi = next(c for c in root.get_children()
	          if c.property_get(Dbusmenu.MENUITEM_PROP_LABEL) == "Quit")
	mi.handle_event("clicked", GLib.Variant("i", 0), 0)
	assert fired, "clicking the tray entry must reach the GTK menu item"
