"""StatusNotifierItem over D-Bus, with no toolkit dependency.

This speaks the same protocol libayatana-appindicator does -- org.kde.
StatusNotifierItem for the item, com.canonical.dbusmenu (via libdbusmenu-glib)
for the menu -- so a panel cannot tell the two apart. It exists because
AppIndicator is GTK3-only: `libayatana-appindicator` links `gtk3` and
`libdbusmenu-gtk3`, there is no GTK4 build, and loading it inside a GTK4
process is an ABI conflict. See issue #12.

Nothing here imports Gtk, deliberately. It works unchanged under GTK3 and
GTK4, and would still work under a Qt front end. Building the menu *model* is
the caller's job: `set_menu_root()` takes a Dbusmenu.Menuitem tree, so the one
piece that must know about the UI toolkit lives outside this module.
"""
import logging
import os

import gi

gi.require_version("Dbusmenu", "0.4")
from gi.repository import Dbusmenu, Gio, GLib  # noqa: E402

log = logging.getLogger("SNI")

WATCHER_NAME = "org.kde.StatusNotifierWatcher"
WATCHER_PATH = "/StatusNotifierWatcher"
WATCHER_IFACE = "org.kde.StatusNotifierWatcher"
ITEM_IFACE = "org.kde.StatusNotifierItem"
ITEM_PATH = "/StatusNotifierItem"
MENU_PATH = "/StatusNotifierItem/Menu"

# Only what a panel actually reads. Property values are served from
# StatusNotifierItem._props; the methods are forwarded to the callbacks.
ITEM_XML = """
<node>
  <interface name="org.kde.StatusNotifierItem">
    <property name="Category" type="s" access="read"/>
    <property name="Id" type="s" access="read"/>
    <property name="Title" type="s" access="read"/>
    <property name="Status" type="s" access="read"/>
    <property name="WindowId" type="i" access="read"/>
    <property name="IconName" type="s" access="read"/>
    <property name="IconThemePath" type="s" access="read"/>
    <property name="OverlayIconName" type="s" access="read"/>
    <property name="AttentionIconName" type="s" access="read"/>
    <property name="AttentionMovieName" type="s" access="read"/>
    <property name="IconAccessibleDesc" type="s" access="read"/>
    <property name="AttentionAccessibleDesc" type="s" access="read"/>
    <property name="ToolTip" type="(sa(iiay)ss)" access="read"/>
    <property name="ItemIsMenu" type="b" access="read"/>
    <property name="Menu" type="o" access="read"/>
    <method name="Activate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="SecondaryActivate">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="ContextMenu">
      <arg name="x" type="i" direction="in"/>
      <arg name="y" type="i" direction="in"/>
    </method>
    <method name="Scroll">
      <arg name="delta" type="i" direction="in"/>
      <arg name="orientation" type="s" direction="in"/>
    </method>
    <signal name="NewTitle"/>
    <signal name="NewIcon"/>
    <signal name="NewAttentionIcon"/>
    <signal name="NewOverlayIcon"/>
    <signal name="NewToolTip"/>
    <signal name="NewStatus">
      <arg name="status" type="s"/>
    </signal>
  </interface>
</node>
"""


class StatusNotifierItem:
	"""One tray item. Call publish() to make it visible, unpublish() to drop it."""

	def __init__(self, item_id, title, category="ApplicationStatus", on_activate=None):
		self._on_activate = on_activate
		self._conn = None
		self._reg_id = 0
		self._name_id = 0
		self._menu_server = None
		self._published = False
		# Mirrors what libayatana-appindicator publishes, so panels behave the
		# same: the tooltip carries the title and nothing else, and the text
		# given to set_icon() lands in IconAccessibleDesc rather than in it.
		self._props = {
			"Category": GLib.Variant("s", category),
			"Id": GLib.Variant("s", item_id),
			"Title": GLib.Variant("s", title),
			"Status": GLib.Variant("s", "Active"),
			"WindowId": GLib.Variant("i", 0),
			"IconName": GLib.Variant("s", ""),
			"IconThemePath": GLib.Variant("s", ""),
			"OverlayIconName": GLib.Variant("s", ""),
			"AttentionIconName": GLib.Variant("s", ""),
			"AttentionMovieName": GLib.Variant("s", ""),
			"IconAccessibleDesc": GLib.Variant("s", ""),
			"AttentionAccessibleDesc": GLib.Variant("s", ""),
			"ToolTip": GLib.Variant("(sa(iiay)ss)", ("", [], title, "")),
			"ItemIsMenu": GLib.Variant("b", True),
			"Menu": GLib.Variant("o", MENU_PATH),
		}

	# ---- lifecycle ----------------------------------------------------

	def publish(self) -> None:
		"""Export the object, take a bus name and register with the watcher.

		Raises NotImplementedError when no watcher is running, which is what
		the caller needs in order to fall back to another backend.
		"""
		self._conn = Gio.bus_get_sync(Gio.BusType.SESSION, None)
		if not self._watcher_present():
			raise NotImplementedError("no %s on the session bus" % WATCHER_NAME)

		node = Gio.DBusNodeInfo.new_for_xml(ITEM_XML)
		self._reg_id = self._conn.register_object(
			ITEM_PATH, node.interfaces[0], self._on_method, self._on_get, None)

		# A unique well-known name is what the spec asks for; the watcher is
		# also happy with the unique connection name, but panels that key off
		# the name pattern behave better with this one.
		name = "org.kde.StatusNotifierItem-%d-1" % os.getpid()
		self._name_id = Gio.bus_own_name_on_connection(
			self._conn, name, Gio.BusNameOwnerFlags.NONE, None, None)

		self._conn.call_sync(
			WATCHER_NAME, WATCHER_PATH, WATCHER_IFACE, "RegisterStatusNotifierItem",
			GLib.Variant("(s)", (name,)), None, Gio.DBusCallFlags.NONE, 2000, None)
		self._published = True
		log.debug("registered %s with %s", name, WATCHER_NAME)

	def unpublish(self) -> None:
		if self._reg_id:
			self._conn.unregister_object(self._reg_id)
			self._reg_id = 0
		if self._name_id:
			Gio.bus_unown_name(self._name_id)
			self._name_id = 0
		self._menu_server = None
		self._published = False

	def _watcher_present(self) -> bool:
		try:
			owner = self._conn.call_sync(
				"org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
				"NameHasOwner", GLib.Variant("(s)", (WATCHER_NAME,)), None,
				Gio.DBusCallFlags.NONE, 2000, None)
			return bool(owner.unpack()[0])
		except GLib.Error:
			return False

	# ---- the bits the caller drives ------------------------------------

	def set_menu_root(self, root: Dbusmenu.Menuitem) -> None:
		"""Export `root` as this item's menu. Keeps a reference: dropping the
		server would take the menu off the bus while the panel still points at
		it."""
		self._menu_server = Dbusmenu.Server.new(MENU_PATH)
		self._menu_server.set_root(root)

	def set_icon(self, icon_name: str, accessible_desc: str = "") -> None:
		self._props["IconName"] = GLib.Variant("s", icon_name or "")
		self._props["IconAccessibleDesc"] = GLib.Variant("s", accessible_desc or "")
		self._emit("NewIcon")

	def set_status(self, active: bool) -> None:
		status = "Active" if active else "Passive"
		self._props["Status"] = GLib.Variant("s", status)
		self._emit("NewStatus", GLib.Variant("(s)", (status,)))

	def set_icon_theme_path(self, path: str) -> None:
		"""Where the panel should look for the icon names, on top of the icon
		theme. Lets a build tree show its own icons."""
		self._props["IconThemePath"] = GLib.Variant("s", path or "")
		self._emit("NewIcon")

	# ---- D-Bus plumbing -------------------------------------------------

	def _emit(self, signal, args=None) -> None:
		if self._published and self._conn:
			self._conn.emit_signal(None, ITEM_PATH, ITEM_IFACE, signal, args)

	def _on_get(self, conn, sender, path, iface, prop):
		return self._props.get(prop)

	def _on_method(self, conn, sender, path, iface, method, params, invocation, data=None):
		if method in ("Activate", "SecondaryActivate") and self._on_activate:
			self._on_activate()
		invocation.return_value(None)
