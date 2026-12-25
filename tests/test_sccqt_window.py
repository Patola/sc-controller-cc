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
	user, installed = tmp_path / "c/scc-cc/profiles", tmp_path / "share/scc-cc/default_profiles"
	for path in (user / "Game.sccprofile", user / "Other.sccprofile", installed / "Desktop.sccprofile"):
		path.parent.mkdir(parents=True, exist_ok=True)
		path.write_text(TEXT)
	fake = FakeDaemon(socket_path(), profile_dirs=[user, installed])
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
