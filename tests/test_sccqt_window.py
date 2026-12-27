# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The Qt interface's window, used through its controls against a stand-in daemon.

Written without reference to `scc_cc`.
"""

import json
from pathlib import Path

import pytest

for module in ("QtNetwork", "QtQml", "QtQuick", "QtTest"):
	pytest.importorskip(f"PySide6.{module}", exc_type=ImportError)

from PySide6.QtCore import QMetaObject, QObject, QPoint, Qt, QUrl
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from sccqt_helpers import FakeDaemon, app, run_for, wait_for

import sccqt
from sccqt.backend import Backend
from sccqt.client import DaemonClient
from sccqt.profiles import socket_path

TEXT = '{"_": "Notes", "buttons": {"A": {"action": "button(KEY_A)"}}, "gyro": {"action": "mouse()"}, "version": 1.4}'


class Window:
	"""The program as it runs, and ways to look at and use it."""

	def __init__(self):
		self.warnings = []
		self.client = DaemonClient(socket_path(), retry_ms=20)
		self.backend = Backend(self.client)
		self.engine = QQmlApplicationEngine()
		self.engine.warnings.connect(lambda found: self.warnings.extend(w.toString() for w in found))
		self.engine.setInitialProperties({"backend": self.backend})
		self.engine.load(QUrl.fromLocalFile(str(Path(sccqt.__file__).parent / "Main.qml")))
		assert self.engine.rootObjects(), self.warnings
		self.root = self.engine.rootObjects()[0]
		self.client.start()

	def items(self, name):
		"""The visible items with this name, from top to bottom."""

		def walk(item):
			yield item
			for child in item.childItems():
				yield from walk(child)

		app.processEvents()
		found = [i for i in walk(self.root.contentItem().parentItem() or self.root.contentItem())]
		found = [i for i in found if i.objectName() == name and i.isVisible()]
		return sorted(found, key=lambda i: i.mapToScene(QPoint(0, 0)).y())

	def item(self, name) -> QQuickItem:
		[found] = self.items(name)
		return found

	def text(self, name):
		return [i.property("text") for i in self.items(name)]

	def click(self, item):
		"""Click with the mouse, so that something in the way is noticed."""
		run_for(0.05)
		centre = item.mapToScene(QPoint(int(item.width() / 2), int(item.height() / 2))).toPoint()
		QTest.mouseClick(self.root, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, centre)
		app.processEvents()

	def choose(self, combo, index):
		"""Pick an entry of a pulldown with the keyboard."""
		self.click(combo)
		wait_for(lambda: combo.property("down"))
		if index >= 0:
			QTest.keyClick(self.root, Qt.Key.Key_Home)
		for _ in range(index):
			QTest.keyClick(self.root, Qt.Key.Key_Down)
		QTest.keyClick(self.root, Qt.Key.Key_Return)
		wait_for(lambda: not combo.property("down"))


@pytest.fixture
def setup(tmp_path, monkeypatch):
	monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "c"))
	monkeypatch.setenv("XDG_DATA_DIRS", str(tmp_path / "share"))
	user, installed = tmp_path / "c/scc-cc/profiles", tmp_path / "source folder/default_profiles"
	usual = tmp_path / "share/scc-cc/default_profiles"  # only looked at if the daemon gives no directory
	for path in (
		user / "Game.sccprofile", user / "Other.sccprofile", installed / "Desktop.sccprofile",
		usual / "Desktop.sccprofile", usual / "Usual.sccprofile",
	):  # fmt: skip
		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_text(TEXT)
	fake = FakeDaemon(socket_path(), profile_dirs=[user, installed], shared_data=installed.parent)
	fake.start()
	window = Window()
	wait_for(lambda: window.client.connected)
	yield window, fake, user, installed
	window.client.stop()
	fake.stop()
	run_for(0.05)
	window.engine.deleteLater()
	run_for(0.05)
	assert window.warnings == []


def test_daemon_status(setup):
	window, fake, *_ = setup
	assert window.text("status") == ["Connected to the daemon, version 0.6.1.5"]
	assert window.items("noControllers")
	fake.send("Error: cannot open <b>/dev/uinput</b>")
	wait_for(lambda: window.text("daemonError") == ["Problem: cannot open <b>/dev/uinput</b>"])
	fake.send("Ready.")
	wait_for(lambda: not window.items("daemonError"))
	fake.stop()
	wait_for(lambda: window.text("status") != ["Connected to the daemon, version 0.6.1.5"])
	assert not window.items("noControllers")
	fake.start()
	wait_for(lambda: window.text("status") == ["Connected to the daemon, version 0.6.1.5"])


def test_controllers_and_their_profiles(setup):
	window, fake, user, installed = setup
	fake.plug("a", "sc2", profile=f"{user}/Other.sccprofile")
	fake.plug("b", "newpad", profile="/elsewhere/Strange.sccprofile")
	wait_for(lambda: window.text("controllerName") == ["Steam Controller 2", "newpad"])
	assert window.text("profileInUse") == ["Profile in use: Other", "Profile in use: Strange"]
	first, second = window.items("profileChoice")
	assert (first.property("currentIndex"), first.property("displayText")) == (1, "Other")
	# Not in the list, so nothing is shown as selected
	assert (second.property("currentIndex"), second.property("displayText")) == (-1, "Choose a profile")
	fake.unplug("a")
	wait_for(lambda: window.text("controllerName") == ["newpad"])


@pytest.mark.parametrize(
	("driver", "name"),
	[
		("sc", "Steam Controller"),
		("scbt", "Steam Controller"),
		("sc2", "Steam Controller 2"),
		("deck", "Steam Deck"),
		("ds4", "DualShock 4"),
		("ds4bt_hidraw", "DualShock 4"),
		("ds4evdev", "DualShock 4"),
		("ds5", "DualSense"),
		("ds5bt_hidraw", "DualSense"),
		("ds5evdev", "DualSense"),
		("hid", "Game controller"),
		("evdev", "Game controller"),
		("rpad", "Network gamepad"),
		("fake", "Test controller"),
		("ds4_new", "ds4_new"),  # not in docs/protocol.md, so shown as it is
	],
)
def test_controller_names(setup, driver, name):
	window, fake, *_ = setup
	fake.plug("a", driver)
	wait_for(lambda: window.items("controllerName"))
	assert window.text("controllerName") == [name]


def test_choosing_a_profile(setup):
	window, fake, user, installed = setup
	fake.plug("a", profile=f"{user}/Game.sccprofile")
	fake.plug("b", profile="/elsewhere/Strange.sccprofile")
	wait_for(lambda: len(window.items("profileChoice")) == 2)
	combo = window.items("profileChoice")[1]
	window.choose(combo, -1)  # Enter with nothing selected does nothing
	assert combo.property("displayText") == "Choose a profile"
	assert not fake.received
	window.choose(combo, 0)  # the first entry works although nothing was selected
	wait_for(lambda: fake.profiles["b"] == f"{user}/Game.sccprofile")
	wait_for(lambda: combo.property("currentIndex") == 0)
	window.choose(combo, 2)
	wait_for(lambda: combo.property("displayText") == "Desktop (installed)")
	assert fake.received[-2:] == ["Controller: b", "Profile: Desktop"]
	assert fake.profiles["a"] == f"{user}/Game.sccprofile"


def labels(window):
	return [p["label"] for p in window.backend.profiles]


def reconnect(window, fake, shared_data):
	"""Have another daemon take the place of this one."""
	fake.stop()
	wait_for(lambda: not window.client.connected)
	fake.shared_data = shared_data
	if shared_data:
		fake.profile_dirs[1] = f"{shared_data}/default_profiles"
	fake.start()
	wait_for(lambda: window.client.connected and window.client.controllers)


def test_installed_profile_with_the_name_of_a_user_profile(setup):
	window, fake, user, installed = setup
	(user / "Desktop.sccprofile").write_text(TEXT)
	fake.plug("a", profile=f"{user}/Desktop.sccprofile")
	wait_for(lambda: window.items("profileChoice") and len(labels(window)) == 4)
	assert labels(window) == ["Desktop", "Game", "Other", "Desktop (installed)"]
	combo = window.item("profileChoice")
	assert combo.property("displayText") == "Desktop"
	window.choose(combo, 3)
	wait_for(lambda: combo.property("displayText") == "Desktop (installed)")
	assert fake.received[-1] == f"Profile: {installed}/Desktop.sccprofile"
	assert fake.profiles["a"] == f"{installed}/Desktop.sccprofile"
	assert window.items("notice") == []


@pytest.mark.parametrize("version", ["0.6.1.4", "0.6.1.5.dev1"])
def test_daemon_that_does_not_give_the_directory(setup, version):
	"""Installed profiles are looked for in the usual places, and chosen by name."""
	window, fake, user, installed = setup
	fake.plug("a", profile=f"{user}/Game.sccprofile")
	fake.version = version
	reconnect(window, fake, None)
	wait_for(lambda: window.items("profileChoice"))
	assert labels(window) == ["Game", "Other", "Desktop (installed)", "Usual (installed)"]
	combo = window.item("profileChoice")
	window.choose(combo, 2)
	wait_for(lambda: fake.profiles["a"] == f"{installed}/Desktop.sccprofile")
	assert fake.received[-1] == "Profile: Desktop"
	# It is not the one in the list, so that one is not shown as selected
	wait_for(lambda: combo.property("displayText") == "Choose a profile")
	assert window.text("profileInUse") == ["Profile in use: Desktop"]

	(user / "Desktop.sccprofile").write_text(TEXT)
	wait_for(lambda: len(labels(window)) == 5)
	window.choose(combo, 3)  # now by path, which is a guess, and wrong here
	wait_for(lambda: window.text("notice") == ["Cannot use “Desktop”: profile not found"])
	assert fake.profiles["a"] == f"{installed}/Desktop.sccprofile"


def test_reconnecting_to_a_daemon_with_another_directory(setup, tmp_path):
	window, fake, user, installed = setup
	other = tmp_path / "mount/default_profiles"
	other.mkdir(parents=True)
	for name in ("Desktop", "New"):
		(other / f"{name}.sccprofile").write_text(TEXT)
	fake.plug("a", profile=f"{installed}/Desktop.sccprofile")
	wait_for(lambda: window.items("profileChoice"))
	assert window.item("profileChoice").property("displayText") == "Desktop (installed)"
	watched = window.backend._watcher.directories
	assert set(watched()) == {str(user), str(installed)}

	reconnect(window, fake, other.parent)
	wait_for(lambda: window.items("profileChoice"))
	assert labels(window) == ["Game", "Other", "Desktop (installed)", "New (installed)"]
	assert set(watched()) == {str(user), str(other)}
	# In use is still the file of the first daemon, which is not in the list now
	assert window.item("profileChoice").property("displayText") == "Choose a profile"
	assert window.text("profileInUse") == ["Profile in use: Desktop"]
	(other / "Newer.sccprofile").write_text(TEXT)
	wait_for(lambda: len(labels(window)) == 5)
	assert not [line for line in fake.received if line.startswith("Profile")]


def test_files_without_a_connection(setup, tmp_path):
	window, fake, user, installed = setup
	store = tmp_path / "store"
	installed.rename(store)
	installed.symlink_to(store)
	# Only the daemon's directory tells that this file is an installed one
	window.backend.openPath(str(store / "Desktop.sccprofile"))
	assert not window.item("saveButton").property("enabled")
	fake.stop()
	wait_for(lambda: not window.client.connected)
	assert not window.item("saveButton").property("enabled")
	window.backend.save()
	assert "came with the program" in window.text("notice")[0]
	assert (store / "Desktop.sccprofile").read_text() == TEXT

	assert window.backend.saveAs("Copy", False) == ""
	assert window.item("saveButton").property("enabled")
	window.click(window.item("saveButton"))
	assert window.text("notice") == [f"Saved {user}/Copy.sccprofile"]
	window.backend.openPath(str(user / "Game.sccprofile"))
	assert window.text("openedName") == ["Game"]


def test_file_opened_before_the_daemon_gives_the_directory(setup, tmp_path):
	window, fake, user, installed = setup
	fake.plug("a")
	shared, store = tmp_path / "shared", tmp_path / "store"
	shared.mkdir()
	store.mkdir()
	(shared / "default_profiles").symlink_to(store)
	(store / "Desktop.sccprofile").write_text(TEXT)
	window.backend.openPath(str(store / "Desktop.sccprofile"))
	assert window.item("saveButton").property("enabled")
	reconnect(window, fake, shared)
	assert not window.item("saveButton").property("enabled")


def test_refused_profile_is_not_shown_as_selected(setup):
	window, fake, user, installed = setup
	fake.plug("a", profile=f"{user}/Game.sccprofile")
	wait_for(lambda: window.items("profileChoice"))
	fake.profile_dirs = []
	combo = window.item("profileChoice")
	window.choose(combo, 1)
	wait_for(lambda: window.text("notice") == ["Cannot use “Other”: profile not found"])
	assert combo.property("displayText") == "Game"
	assert window.text("profileInUse") == ["Profile in use: Game"]


def test_new_files_appear_without_changing_the_selection(setup):
	window, fake, user, installed = setup
	fake.plug("a", profile=f"{user}/Other.sccprofile")
	wait_for(lambda: window.items("profileChoice"))
	combo = window.item("profileChoice")
	(user / "Another.sccprofile").write_text(TEXT)
	wait_for(lambda: combo.property("count") == 4)
	assert combo.property("currentText") == "Other"
	(user / "Other.sccprofile").unlink()
	wait_for(lambda: combo.property("count") == 3)
	assert combo.property("displayText") == "Choose a profile"
	assert not [line for line in fake.received if line.startswith("Profile")]


def test_open_and_save(setup):
	window, fake, user, installed = setup
	assert not window.item("saveButton").property("enabled")
	path = user / "Game.sccprofile"
	fake.plug("a", profile=str(path))
	wait_for(lambda: window.items("openInUseButton"))
	window.click(window.item("openInUseButton"))
	assert window.text("openedName") == ["Game"]
	assert window.text("openedSummary") == ["Buttons: 1. Sticks, pads, triggers and gyro: 1. Menus: 0."]
	assert path.read_text() == TEXT
	window.click(window.item("saveButton"))
	assert window.text("notice") == [f"Saved {path}"]
	assert path.read_text() != TEXT  # another layout
	assert json.loads(path.read_text()) == json.loads(TEXT)


def test_installed_profile_can_only_be_copied(setup):
	window, fake, user, installed = setup
	window.backend.openPath(str(installed / "Desktop.sccprofile"))
	assert not window.item("saveButton").property("enabled")
	window.click(window.item("saveAsButton"))
	wait_for(lambda: window.items("confirmSaveAs"))
	assert window.item("nameField").property("text") == "Desktop"
	assert window.item("confirmSaveAs").property("text") == "Save"
	run_for(0.3)
	window.click(window.item("confirmSaveAs"))
	wait_for(lambda: not window.items("confirmSaveAs"))
	assert json.loads((user / "Desktop.sccprofile").read_text()) == json.loads(TEXT)
	assert (installed / "Desktop.sccprofile").read_text() == TEXT
	assert window.item("saveButton").property("enabled")


def test_save_as_says_when_it_replaces(setup):
	window, fake, user, installed = setup
	window.backend.openPath(str(user / "Game.sccprofile"))
	window.click(window.item("saveAsButton"))
	wait_for(lambda: window.items("confirmSaveAs"))
	assert window.item("confirmSaveAs").property("text") == "Replace"
	window.item("nameField").setProperty("text", "a/b")
	assert window.item("confirmSaveAs").property("text") == "Save"
	QMetaObject.invokeMethod(window.root.findChild(QObject, "saveAsDialog"), "save")
	assert "cannot contain" in window.text("saveAsMessage")[0]
	window.item("nameField").setProperty("text", "New")
	QMetaObject.invokeMethod(window.root.findChild(QObject, "saveAsDialog"), "save")
	wait_for(lambda: not window.items("confirmSaveAs"))
	assert (user / "New.sccprofile").exists()


def test_bad_file_leaves_the_opened_one(setup):
	window, fake, user, installed = setup
	window.backend.openPath(str(user / "Game.sccprofile"))
	(user / "Bad.sccprofile").write_text("{,}")
	window.backend.openUrl(QUrl.fromLocalFile(str(user / "Bad.sccprofile")))
	assert window.text("openedName") == ["Game"]
	assert "Cannot open" in window.text("notice")[0]


def test_every_controller_has_a_settings_button(setup):
	window, fake, user, installed = setup
	fake.plug("a", "ds4")
	fake.plug("b", "ds5")
	wait_for(lambda: len(window.items("settingsButton")) == 2)
	window.click(window.items("settingsButton")[1])
	wait_for(lambda: window.text("settingsTitle") == ["Settings of DualSense"])
	fake.unplug("a")  # another controller does not close the page
	run_for(0.1)
	assert window.text("settingsTitle") == ["Settings of DualSense"]
	wait_for(lambda: not window.root.findChild(QObject, "stack").property("busy"))
	window.click(window.item("backButton"))
	wait_for(lambda: not window.items("settingsTitle"))
	window.click(window.item("settingsButton"))
	wait_for(lambda: window.items("settingsTitle"))
	fake.unplug("b")  # this one does
	wait_for(lambda: not window.items("settingsTitle"))
	assert window.items("noControllers")
