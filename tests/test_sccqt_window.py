# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""The Qt interface's window, used through its controls against a stand-in daemon.

Written without reference to `scc_cc`.
"""

import json
from pathlib import Path

import pytest

for module in ("QtNetwork", "QtQml", "QtQuick", "QtSvg", "QtTest"):
	pytest.importorskip(f"PySide6.{module}", exc_type=ImportError)

from PySide6.QtCore import QMetaObject, QObject, QPoint, QPointF, Qt, QUrl, Slot
from PySide6.QtGui import QDesktopServices
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuick import QQuickItem
from PySide6.QtTest import QTest
from sccqt_helpers import FakeDaemon, app, run_for, wait_for

import sccqt
from sccprofile import Profile
from sccqt.backend import Backend
from sccqt.client import DaemonClient
from sccqt.picture import register
from sccqt.profiles import socket_path

ROOT = Path(__file__).parent.parent
CORPUS = sorted([
	*ROOT.glob("default_profiles/*.sccprofile"), *ROOT.glob("default_profiles/.*.sccprofile"),
	*ROOT.glob("profile_examples/*.sccprofile"),
])  # fmt: skip
SC2 = {"driver": "sc2", "flags": 145, "config": "sc2.config.json"}
TEXT = '{"_": "Notes", "buttons": {"A": {"action": "button(KEY_A)"}}, "gyro": {"action": "mouse()"}, "version": 1.4}'

register()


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
		self.root.setWidth(1450)  # it opens smaller, as the test display is small
		self.root.setHeight(790)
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

	def click_area(self, picture, area):
		"""Click in the middle of an area of a picture."""
		self.click_at(picture, self.point_of(picture, area))

	def point_of(self, picture, area):
		"""A point that is surely in the area: the middle of a trigger is close to the button below it."""
		rect, transform = next((r, t) for a, r, t in picture.picture.areas if a == area)
		inside = QPointF(rect.center().x(), rect.y() + rect.height() * 0.3)
		point, box, shown = transform.map(inside), picture.picture.view_box, picture.shown_rect()
		scale = shown.width() / box.width()
		return QPointF(shown.x() + (point.x() - box.x()) * scale, shown.y() + (point.y() - box.y()) * scale)

	def click_at(self, item, point):
		run_for(0.05)
		at = item.mapToScene(point).toPoint()
		QTest.mouseMove(self.root, at)
		QTest.mouseClick(self.root, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, at)
		app.processEvents()

	def open_editor(self, key):
		"""Click an input, and wait until its dialog can be used."""
		self.click(self.item(f"input {key}"))
		wait_for(lambda: self.items("okButton"))
		run_for(0.3)

	def press_ok(self):
		self.click(self.item("okButton"))
		wait_for(lambda: not self.items("okButton"))

	def type_action(self, text):
		area = self.item("actionText")
		area.forceActiveFocus()
		QTest.keyClick(self.root, Qt.Key.Key_A, Qt.KeyboardModifier.ControlModifier)
		QTest.keyClick(self.root, Qt.Key.Key_Delete)
		for char in text:
			QTest.keyClick(self.root, char)
		app.processEvents()

	def does(self, key):
		[text] = self.text(f"does {key}")
		return text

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
	(installed.parent / "images").symlink_to(ROOT / "images")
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


def opened(window):
	return window.backend.opened and window.backend.opened["name"]


def profile_commands(fake):
	return [line.removeprefix("Profile: ") for line in fake.received if line.startswith("Profile: ")]


def action_in(path, key="A"):
	return Profile.load(path).button(key).action_text


def plug_game(window, fake, user, **controller):
	fake.plug("a", profile=f"{user}/Game.sccprofile", **(controller or SC2))
	wait_for(lambda: opened(window) == "Game")
	run_for(0.05)
	return user / "Game.sccprofile"


# -- the daemon, controllers and profiles --------------------------------------


def test_daemon_status(setup):
	window, fake, *_ = setup
	assert window.text("status") == []
	assert window.items("noControllers")
	fake.send("Error: cannot open <b>/dev/uinput</b>")
	wait_for(lambda: window.text("daemonError") == ["Problem: cannot open <b>/dev/uinput</b>"])
	fake.send("Ready.")
	wait_for(lambda: not window.items("daemonError"))
	fake.stop()
	wait_for(lambda: window.text("status"))
	assert "scc-cc-daemon start" in window.text("status")[0]
	assert not window.items("noControllers")
	fake.start()
	wait_for(lambda: not window.text("status"))


def test_conflict_with_steam(setup):
	window, fake, user, _ = setup
	path = plug_game(window, fake, user, driver="ds4bt_hidraw")
	assert not window.items("conflict")
	fake.conflict("a")
	wait_for(lambda: window.items("conflict"))
	assert window.text("conflict")[0].startswith("Steam is also using this controller")
	assert not window.items("daemonError")

	# Other messages are shown as well, and editing works
	fake.send("Error: cannot open /dev/uinput")
	wait_for(lambda: window.items("daemonError"))
	change_a(window)
	path.write_text(TEXT.replace("Notes", "Changed"))
	window.click(window.item("saveButton"))
	wait_for(lambda: window.backend.notice)
	assert window.root.property("footer").isVisible()
	assert window.items("conflict") and window.items("daemonError")
	fake.end_conflict("a")
	wait_for(lambda: not window.items("conflict"))
	assert window.items("daemonError") and window.backend.notice


class Browser(QObject):
	"""Takes the links that would open in the user's browser."""

	def __init__(self):
		super().__init__()
		self.opened = []

	@Slot(QUrl)
	def open(self, url):
		self.opened.append(url.toString())


def test_conflict_links_to_the_way_around_it(setup):
	window, fake, user, _ = setup
	fake.plug("a", "<b>&pad", profile=f"{user}/Game.sccprofile")
	fake.plug("b", "ds4bt_hidraw", profile=f"{user}/Game.sccprofile")
	fake.conflict("a")
	wait_for(lambda: window.items("conflict"))
	label = window.item("conflict")
	assert "using &lt;b&gt;&amp;pad, so" in label.property("text")
	assert "PlayStation Controller Support" not in label.property("text")  # turning it off does not help
	browser = Browser()
	QDesktopServices.setUrlHandler("https", browser, "open")
	try:
		for x in range(5, int(label.width()), 20):
			if browser.opened:
				break
			window.click_at(label, QPointF(x, label.height() / 2))
	finally:
		QDesktopServices.unsetUrlHandler("https")
	[link] = browser.opened
	page, _, section = link.partition("#")
	assert page == "https://github.com/Patola/sc-controller-cc"
	headings = [line.lstrip("# ") for line in (ROOT / "README.md").read_text().splitlines() if line.startswith("#")]
	assert section in [heading.lower().replace(" ", "-") for heading in headings]


def test_conflict_in_the_greeting_and_a_lost_connection(setup):
	window, fake, user, _ = setup
	plug_game(window, fake, user, driver="ds4bt_hidraw")
	fake.stop()
	wait_for(lambda: window.text("status"))
	fake.conflicts = {"a": "steam"}
	fake.start()
	wait_for(lambda: window.items("conflict"))
	fake.stop()
	wait_for(lambda: window.text("status"))
	assert not window.items("conflict")


def test_dismissing_a_conflict(setup):
	window, fake, user, _ = setup
	plug_game(window, fake, user, driver="ds4bt_hidraw")
	fake.conflict("a")
	wait_for(lambda: window.items("conflict"))
	window.click(window.item("dismissConflict"))
	assert not window.items("conflict")
	fake.plug("b", profile=f"{user}/Game.sccprofile")  # something else changes
	fake.conflict("a")
	wait_for(lambda: len(window.backend.controllers) == 2)
	run_for(0.05)
	assert not window.items("conflict")
	fake.end_conflict("a")
	fake.conflict("a")
	wait_for(lambda: window.items("conflict"))


def test_conflicts_of_two_controllers(setup):
	window, fake, user, _ = setup
	fake.plug("a", "ds4bt_hidraw", profile=f"{user}/Game.sccprofile")
	fake.plug("b", "ds5bt_hidraw", profile=f"{user}/Game.sccprofile")
	fake.conflict("b")
	wait_for(lambda: window.items("conflict"))
	assert window.text("conflict")[0].startswith("Steam is also using DualSense,")  # though the other is chosen
	fake.conflict("a")
	wait_for(lambda: len(window.items("conflict")) == 2)
	window.click(window.items("dismissConflict")[0])
	[left] = window.text("conflict")
	assert "DualSense" in left
	fake.unplug("b")
	wait_for(lambda: not window.items("conflict"))


def test_conflict_with_an_unknown_program(setup):
	window, fake, user, _ = setup
	plug_game(window, fake, user, driver="ds4bt_hidraw")
	fake.conflict("a", "<b>other</b> program")
	wait_for(lambda: window.items("conflict"))
	[text] = window.text("conflict")
	assert "<b>other</b> program" in text and "Steam" not in text


def test_the_first_controller_is_shown_with_its_profile(setup):
	window, fake, user, installed = setup
	assert window.text("openedName") == ["No profile is open."]
	assert not window.item("input A").isEnabled()
	fake.plug("a", "sc2", profile=f"{user}/Other.sccprofile")
	wait_for(lambda: opened(window) == "Other")
	fake.plug("b", "newpad", profile=f"{installed}/Desktop.sccprofile")
	wait_for(lambda: len(window.backend.controllers) == 2)
	assert opened(window) == "Other"
	controllers, profiles = window.item("controllerChoice"), window.item("profileChoice")
	assert controllers.property("displayText") == "Steam Controller 2"
	assert profiles.property("displayText") == "Other"
	window.choose(controllers, 1)
	wait_for(lambda: opened(window) == "Desktop")
	assert controllers.property("displayText") == "newpad"
	assert profiles.property("displayText") == "Desktop (installed)"
	assert not profile_commands(fake)
	fake.unplug("b")
	wait_for(lambda: opened(window) == "Other")
	fake.unplug("a")
	wait_for(lambda: window.items("noControllers"))
	assert opened(window) == "Other"  # and it can still be edited


def test_two_controllers_of_one_kind_are_told_apart(setup):
	window, fake, user, installed = setup
	fake.plug("a", "ds4bt_hidraw", profile=f"{user}/Game.sccprofile")
	fake.plug("b", "ds4", profile=f"{user}/Game.sccprofile")
	wait_for(lambda: len(window.backend.controllers) == 2)
	assert window.item("controllerChoice").property("displayText") == "DualShock 4 (a)"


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
	wait_for(lambda: window.backend.current)
	assert window.backend.current.property("name") == name
	assert not window.items("controllerChoice")  # there is nothing to choose
	fake.plug("b", "deck" if driver != "deck" else "sc")
	wait_for(lambda: window.items("controllerChoice"))
	assert window.item("controllerChoice").property("displayText") == name


def test_icons_of_the_controllers(setup, tmp_path):
	window, fake, *_ = setup
	(tmp_path / "c/scc-cc/config.json").write_text('{"controllers": {"b": {"icon": "ds5-0.svg"}}}')
	fake.plug("a", "ds5")
	fake.plug("b", "ds5")
	wait_for(lambda: len(window.backend.controllers) == 2)
	icons = [c.property("icon").rpartition("/")[2] for c in window.backend.controllers]
	assert icons == ["ds5-1.svg", "ds5-0.svg"]
	assert "source%20folder" in window.backend.current.property("icon")
	fake.unplug("b")
	wait_for(lambda: not window.items("controllerChoice"))


def test_choosing_a_profile(setup):
	window, fake, user, installed = setup
	fake.plug("a", profile=f"{user}/Game.sccprofile")
	fake.plug("b", profile="/elsewhere/Strange.sccprofile")
	wait_for(lambda: len(window.backend.controllers) == 2)
	window.choose(window.item("controllerChoice"), 1)
	combo = window.item("profileChoice")
	# Not in the list, so nothing is shown as selected
	assert (combo.property("currentIndex"), combo.property("displayText")) == (-1, "Choose a profile")
	assert window.text("usage") == ["The controller is using “Strange”, not this profile."]
	window.choose(combo, -1)  # Enter with nothing selected does nothing
	assert combo.property("displayText") == "Choose a profile"
	assert not fake.received
	window.choose(combo, 0)  # the first entry works although nothing was selected
	wait_for(lambda: fake.profiles["b"] == f"{user}/Game.sccprofile")
	wait_for(lambda: combo.property("currentIndex") == 0)
	assert not window.text("usage")
	window.choose(combo, 2)
	wait_for(lambda: combo.property("displayText") == "Desktop (installed)")
	assert opened(window) == "Desktop"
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
	assert opened(window) == "Desktop"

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
	(other / "Newer.sccprofile").write_text(TEXT)
	wait_for(lambda: len(labels(window)) == 5)
	assert not profile_commands(fake)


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
	assert not window.backend.save()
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
	run_for(0.1)
	window.backend.openPath(str(store / "Desktop.sccprofile"))
	assert window.item("saveButton").property("enabled")
	reconnect(window, fake, shared)
	assert not window.item("saveButton").property("enabled")


def test_refused_profile_is_not_shown_as_selected(setup):
	window, fake, user, installed = setup
	plug_game(window, fake, user)
	fake.profile_dirs = []
	combo = window.item("profileChoice")
	window.choose(combo, 1)
	wait_for(lambda: window.text("notice") == ["Cannot use “Other”: profile not found"])
	assert combo.property("displayText") == "Game"
	assert opened(window) == "Game"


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
	assert not profile_commands(fake)


def test_every_controller_has_settings(setup):
	window, fake, user, installed = setup
	fake.plug("a", "ds4")
	fake.plug("b", "ds5")
	wait_for(lambda: len(window.backend.controllers) == 2)
	window.choose(window.item("controllerChoice"), 1)
	window.click(window.item("settingsButton"))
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


# -- saving --------------------------------------------------------------------


def test_save_is_used_by_every_controller_with_that_profile(setup):
	window, fake, user, installed = setup
	path = plug_game(window, fake, user)
	fake.plug("b", profile=str(path))
	fake.plug("c", profile=f"{user}/Other.sccprofile")
	wait_for(lambda: len(window.backend.controllers) == 3)
	assert path.read_text() == TEXT
	window.click(window.item("saveButton"))
	assert window.text("notice") == [f"Saved {path}"]
	assert json.loads(path.read_text()) == json.loads(TEXT)
	wait_for(lambda: len(profile_commands(fake)) == 2)
	run_for(0.1)
	assert profile_commands(fake) == [str(path)] * 2  # although it is the profile in use already
	assert {"Controller: a", "Controller: b"} == {c for c in fake.received if c.startswith("Controller:")}


def test_installed_profile_can_only_be_copied(setup):
	window, fake, user, installed = setup
	fake.plug("a", profile=f"{installed}/Desktop.sccprofile")
	wait_for(lambda: opened(window) == "Desktop")
	assert not window.items("installedHint")
	change_a(window)
	assert window.items("installedHint")
	window.backend.undo()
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
	# The controller goes on with the copy
	wait_for(lambda: fake.profiles["a"] == f"{user}/Desktop.sccprofile")
	wait_for(lambda: window.item("profileChoice").property("displayText") == "Desktop")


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


# -- the picture ----------------------------------------------------------------


@pytest.mark.parametrize("size", [(1060, 800), (820, 560), (1700, 700)])
def test_pointing_and_clicking_on_the_picture(setup, size):
	window, fake, user, installed = setup
	plug_game(window, fake, user)
	window.root.setWidth(size[0])
	window.root.setHeight(size[1])
	run_for(0.1)
	picture = window.item("controllerPicture")
	assert picture.property("path").endswith("sc2.svg")
	for area, key in (("A", "A"), ("DOTS", "DOTS"), ("LPAD", "pad_left"), ("RSTICK", "rstick"), ("LT", "trigger_left")):
		at = picture.mapToScene(window.point_of(picture, area)).toPoint()
		QTest.mouseMove(window.root, at)
		run_for(0.05)
		assert picture.colours.keys() == {area}
		assert [i.property("marked") for i in window.items(f"input {key}")] == [True]
		window.click_area(picture, area)
		wait_for(lambda: window.backend.editor)
		assert window.backend.editor.key == key
		window.backend.cancelEdit()
		wait_for(lambda: not window.items("okButton"))
	QTest.mouseMove(window.root, picture.mapToScene(QPointF(1, 1)).toPoint())
	run_for(0.05)
	assert not picture.colours


def test_inputs_beside_the_picture_highlight_it(setup):
	window, fake, user, installed = setup
	plug_game(window, fake, user)
	picture = window.item("controllerPicture")
	for key, part in (
		("LGRIP2", "LGRIP2"),
		("RSTICKTOUCH", "RSTICKTOUCH"),
		("STICKPRESS", "STICKPRESS"),
		("pad_left", "LPAD"),
	):
		item = window.item(f"input {key}")
		QTest.mouseMove(window.root, item.mapToScene(QPoint(20, 10)).toPoint())
		run_for(0.05)
		assert picture.colours.keys() == {part}


def test_every_input_can_be_reached(setup):
	window, fake, user, installed = setup
	plug_game(window, fake, user)
	for key in window.backend._look.inputs:
		assert len(window.items(f"input {key}")) == 1, key


def test_showing_another_controller(setup):
	window, fake, user, installed = setup
	(user / "Game.sccprofile").write_text(
		'{"buttons": {"CPADPRESS": {"action": "button(BTN_LEFT)"}, "NEW": 5}, "cpad": {}}'
	)
	plug_game(window, fake, user)
	assert not window.items("input cpad")
	fake.plug("b", "ds4", flags=41, config="ds4-config.json", profile=f"{user}/Game.sccprofile")
	wait_for(lambda: len(window.backend.controllers) == 2)
	window.backend.selectController("b")
	wait_for(lambda: window.items("input cpad"))
	assert window.item("controllerPicture").property("path").endswith("ds4.svg")
	assert window.does("CPADPRESS") == "Pressed: Left mouse button"
	assert not window.items("input DOTS")


def test_pushing_in_is_a_line_inside_the_pad(setup):
	"""Each has its own part to click."""
	window, fake, user, installed = setup
	plug_game(window, fake, user)
	for key, pad in (("RPAD", "pad_right"), ("LSTICKTOUCH", "stick")):
		inner, outer = window.item(f"input {key}"), window.item(f"input {pad}")
		box = outer.mapRectToScene(outer.boundingRect())
		assert box.contains(inner.mapRectToScene(inner.boundingRect()))
		for item, wanted in ((inner, key), (outer, pad)):
			at = QPointF(item.width() / 2, 12 if item is outer else item.height() / 2)
			window.click_at(item, at)
			assert window.backend.editor.key == wanted
			window.backend.cancelEdit()
			wait_for(lambda: not window.items("okButton"))


def test_without_pictures(setup, tmp_path):
	window, fake, user, installed = setup
	(tmp_path / "empty/default_profiles").mkdir(parents=True)
	plug_game(window, fake, user)
	reconnect(window, fake, tmp_path / "empty")
	wait_for(lambda: window.items("noPicture"))
	window.open_editor("A")
	assert not window.items("outputsPicture")
	assert window.item("actionText").property("text") == "button(KEY_A)"


# -- editing --------------------------------------------------------------------


def test_choosing_a_button_on_the_picture(setup):
	window, fake, user, installed = setup
	path = plug_game(window, fake, user)
	assert window.does("A") == "A"
	window.open_editor("A")
	assert window.text("editorNow") == ["Now: A"]
	outputs = window.item("outputsPicture")
	window.click_area(outputs, "MOUSE3")
	assert window.item("actionText").property("text") == "button(Keys.BTN_RIGHT)"
	assert window.text("actionMeaning") == ["It will do: Right mouse button"]
	assert outputs.colours["MOUSE3"]
	assert window.does("A") == "A"  # not before OK
	assert not profile_commands(fake)
	window.press_ok()
	assert window.does("A") == "Right mouse button"
	assert window.text("openedName") == ["Game (changed, not saved)"]
	assert path.read_text() == TEXT

	# The controller tries it out at once
	trial = f"{path}.mod"
	wait_for(lambda: fake.profiles["a"] == trial)
	assert action_in(trial) == "button(Keys.BTN_RIGHT)"
	assert window.item("profileChoice").property("displayText") == "Game"
	assert not window.items("usage") and not window.items("notice")

	window.click(window.item("saveButton"))
	assert action_in(path) == "button(Keys.BTN_RIGHT)"
	wait_for(lambda: fake.profiles["a"] == str(path))
	wait_for(lambda: not Path(trial).exists())
	assert window.text("openedName") == ["Game"]


def test_cancel_leaves_everything(setup):
	window, fake, user, installed = setup
	path = plug_game(window, fake, user)
	for button in ("cancelButton", None):
		window.open_editor("A")
		window.click_area(window.item("outputsPicture"), "B")
		if button:
			window.click(window.item(button))
		else:
			QTest.keyClick(window.root, Qt.Key.Key_Escape)
		wait_for(lambda: not window.items("okButton"))
		assert window.does("A") == "A"
		assert not window.backend.opened["modified"]
	assert not profile_commands(fake) and path.read_text() == TEXT


def test_undo_and_redo(setup):
	window, fake, user, installed = setup
	path = plug_game(window, fake, user)
	undo, redo = window.item("undoButton"), window.item("redoButton")
	assert not undo.isEnabled() and not redo.isEnabled()
	window.open_editor("A")
	window.click(window.item("clearButton"))
	window.press_ok()
	assert window.does("A") == "(not set)"
	wait_for(lambda: fake.profiles["a"].endswith(".mod"))
	assert "A" not in Profile.load(f"{path}.mod").buttons
	window.click(undo)
	assert window.does("A") == "A"
	assert not undo.isEnabled() and redo.isEnabled()
	wait_for(lambda: fake.profiles["a"] == str(path))  # nothing is different any more
	wait_for(lambda: not Path(f"{path}.mod").exists())
	window.click(redo)
	assert window.does("A") == "(not set)"
	wait_for(lambda: fake.profiles["a"].endswith(".mod"))
	QTest.keyClick(window.root, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
	wait_for(lambda: window.does("A") == "A")


def test_undo_faster_than_the_daemon(setup):
	window, fake, user, installed = setup
	path = plug_game(window, fake, user)
	for _ in range(3):
		window.backend.edit("A")
		window.backend.editor.choose("B")
		assert window.backend.applyEdit()
		window.backend.undo()
	wait_for(lambda: not window.backend._pending)
	assert fake.profiles["a"] == str(path)
	assert not Path(f"{path}.mod").exists()


def test_typing_an_action(setup):
	window, fake, user, installed = setup
	plug_game(window, fake, user)
	window.open_editor("gyro")
	assert window.items("laterHint") and not window.items("outputsPicture")
	assert window.item("actionText").property("text") == "mouse()"
	window.type_action("mouse(YAW")
	assert "at character 10" in window.text("actionMeaning")[0]
	assert not window.item("okButton").isEnabled()
	window.type_action("mouse(YAW)")
	assert window.item("okButton").isEnabled()
	window.item("nameOfBinding").forceActiveFocus()
	QTest.keyClick(window.root, Qt.Key.Key_Q)
	window.press_ok()
	assert window.does("gyro") == "q"
	assert window.backend._file.profile.inputs["gyro"].to_json() == {"action": "mouse(YAW)", "name": "q"}


def test_grabbing_keys(setup):
	window, fake, user, installed = setup
	plug_game(window, fake, user)
	window.open_editor("A")
	button = window.item("grabButton")
	window.click(button)
	assert button.property("text") == "Press a key…"
	QTest.keyClick(window.root, Qt.Key.Key_Escape)  # does not close the dialog. QTest gives no key code
	assert button.property("text") == "Grab a key"
	assert window.items("okButton")
	assert window.item("actionText").property("text") == "button(KEY_A)"
	assert window.backend.editor.grab([29 + 8, 46 + 8])
	assert window.item("actionText").property("text") == "button(Keys.KEY_LEFTCTRL) and button(Keys.KEY_C)"
	assert window.text("actionMeaning") == ["It will do: Left Ctrl + C"]


def test_nothing_is_marked_that_is_not_the_binding(setup):
	window, fake, user, installed = setup
	(user / "Game.sccprofile").write_text('{"buttons": {"A": {"action": "hold(button(BTN_A), button(BTN_B))"}}}')
	plug_game(window, fake, user)
	window.open_editor("A")
	assert not window.item("outputsPicture").colours
	assert "replaces it" in window.text("replaceHint")[0]
	window.click_area(window.item("outputsPicture"), "A")  # the first that could have been taken for it
	assert window.item("actionText").property("text") == "button(Keys.BTN_A)"
	assert not window.items("replaceHint")


def test_choosing_what_is_chosen_changes_nothing(setup):
	window, fake, user, installed = setup
	(user / "Game.sccprofile").write_text('{"buttons": {"A": {"action": " button( BTN_SOUTH )"}}}')
	plug_game(window, fake, user)
	window.open_editor("A")
	assert window.item("outputsPicture").colours.keys() == {"A"}
	window.click_area(window.item("outputsPicture"), "A")
	window.press_ok()
	assert not window.backend.opened["modified"]


def test_every_part_of_the_picture_can_be_chosen(setup):
	from sccqt.editing import OUTPUTS

	window, fake, user, installed = setup
	plug_game(window, fake, user)
	window.open_editor("X")
	outputs = window.item("outputsPicture")
	for name, action in OUTPUTS.items():
		window.click_area(outputs, name)
		assert window.item("actionText").property("text") == action
		assert not window.backend.editor.error


@pytest.mark.parametrize("path", CORPUS, ids=lambda p: p.name)
def test_opening_every_binding_and_pressing_ok(setup, path):
	"""Through the real text field, in the window."""
	window, fake, user, installed = setup
	(user / "Game.sccprofile").write_text(path.read_text())
	plug_game(window, fake, user)
	profile = window.backend._file.profile
	before = profile.dumps()
	for key in [*profile.inputs, *profile.buttons]:
		window.backend.edit(key)
		app.processEvents()
		assert window.items("actionText")
		assert window.backend.applyEdit()
		app.processEvents()
		window.backend.edit(key)
		app.processEvents()
		window.backend.cancelEdit()
	assert profile.dumps() == before
	assert not window.backend.opened["modified"] and not window.backend.opened["canUndo"]
	assert not profile_commands(fake)


@pytest.mark.parametrize(
	"text", ["type('a\xa0b')", "button(KEY_A)\r\nbutton(KEY_B)", "type('x\u2028y')", " button(KEY_A)\n"]
)
def test_a_text_field_does_not_change_odd_characters(setup, text):
	window, fake, user, installed = setup
	(user / "Game.sccprofile").write_text(json.dumps({"buttons": {"A": {"action": text}}}))
	plug_game(window, fake, user)
	window.open_editor("A")
	QTest.keyClick(window.root, Qt.Key.Key_End, Qt.KeyboardModifier.ControlModifier)
	window.item("actionText").forceActiveFocus()
	QTest.keyClick(window.root, Qt.Key.Key_X)
	assert window.backend.editor.draft.changed
	QTest.keyClick(window.root, Qt.Key.Key_Backspace)
	assert not window.backend.editor.draft.changed
	window.press_ok()
	assert window.backend._file.profile.button("A").action_text == text
	assert not window.backend.opened["modified"]


# -- changes that are not saved ---------------------------------------------------


def change_a(window, output="B"):
	window.backend.edit("A")
	window.backend.editor.choose(output)
	assert window.backend.applyEdit()
	wait_for(lambda: not window.items("okButton"))
	run_for(0.1)


def test_trying_out_an_installed_profile(setup):
	window, fake, user, installed = setup
	fake.plug("a", profile=f"{installed}/Desktop.sccprofile", **SC2)
	wait_for(lambda: opened(window) == "Desktop")
	change_a(window)
	trial = user / "Desktop.sccprofile.mod"
	wait_for(lambda: fake.profiles["a"] == str(trial))
	assert window.item("profileChoice").property("displayText") == "Desktop (installed)"
	assert (installed / "Desktop.sccprofile").read_text() == TEXT
	assert window.backend.saveAs("Mine", False) == ""
	wait_for(lambda: fake.profiles["a"] == f"{user}/Mine.sccprofile" and not trial.exists())
	assert action_in(user / "Mine.sccprofile") == "button(Keys.BTN_B)"


@pytest.mark.parametrize("answer", ["saveChanges", "dropChanges", "keepEditing"])
def test_choosing_another_profile_with_changes(setup, answer):
	window, fake, user, installed = setup
	path = plug_game(window, fake, user)
	change_a(window)
	combo = window.item("profileChoice")
	window.choose(combo, 1)
	wait_for(lambda: window.items(answer))
	assert combo.property("displayText") == "Game"
	run_for(0.3)
	window.click(window.item(answer))
	if answer == "keepEditing":
		run_for(0.2)
		assert window.does("A") == "Gamepad B" and window.backend.opened["modified"]
		assert fake.profiles["a"] == f"{path}.mod"
		return
	wait_for(lambda: opened(window) == "Other")
	wait_for(lambda: not Path(f"{path}.mod").exists())
	assert fake.profiles["a"] == f"{user}/Other.sccprofile"
	assert action_in(path) == ("button(Keys.BTN_B)" if answer == "saveChanges" else "button(KEY_A)")
	assert not window.backend.opened["modified"]


@pytest.mark.parametrize("answer", ["saveChanges", "dropChanges", "keepEditing"])
def test_closing_the_window_with_changes(setup, answer):
	window, fake, user, installed = setup
	path = plug_game(window, fake, user)
	change_a(window)
	wait_for(lambda: fake.profiles["a"].endswith(".mod"))
	window.root.close()
	assert window.root.isVisible()
	wait_for(lambda: window.items(answer))
	run_for(0.3)
	window.click(window.item(answer))
	if answer == "keepEditing":
		run_for(0.2)
		assert window.root.isVisible()
		return
	wait_for(lambda: not window.root.isVisible())
	assert fake.profiles["a"] == str(path)
	assert not Path(f"{path}.mod").exists()
	assert action_in(path) == ("button(Keys.BTN_B)" if answer == "saveChanges" else "button(KEY_A)")


def test_closing_the_window_without_changes(setup):
	window, fake, user, installed = setup
	plug_game(window, fake, user)
	window.root.close()
	wait_for(lambda: not window.root.isVisible())
	assert not profile_commands(fake)


def test_closing_after_an_installed_profile_was_changed(setup):
	"""Saving it needs a name, and the window closes after that."""
	window, fake, user, installed = setup
	fake.plug("a", profile=f"{installed}/Desktop.sccprofile", **SC2)
	wait_for(lambda: opened(window) == "Desktop")
	change_a(window)
	window.root.close()
	wait_for(lambda: window.items("saveChanges"))
	run_for(0.3)
	window.click(window.item("saveChanges"))
	wait_for(lambda: window.items("confirmSaveAs"))
	run_for(0.3)
	window.click(window.item("confirmSaveAs"))
	wait_for(lambda: not window.root.isVisible())
	assert action_in(user / "Desktop.sccprofile") == "button(Keys.BTN_B)"
	assert fake.profiles["a"] == f"{user}/Desktop.sccprofile"


def test_changes_survive_what_happens_to_the_controller(setup):
	window, fake, user, installed = setup
	path = plug_game(window, fake, user)
	change_a(window)
	# Something else, such as a menu on the controller, chooses another profile
	fake.profiles["a"] = f"{user}/Other.sccprofile"
	fake.send(f"Controller profile: a {user}/Other.sccprofile")
	wait_for(lambda: window.text("usage") == ["The controller is using “Other”, not this profile."])
	assert window.does("A") == "Gamepad B" and window.backend.opened["modified"]
	fake.unplug("a")
	wait_for(lambda: window.items("noControllers"))
	assert window.does("A") == "Gamepad B"
	# It comes back with the profile as it is in the file, and gets the changes
	fake.plug("a", profile=str(path), **SC2)
	wait_for(lambda: fake.profiles["a"] == f"{path}.mod")
	assert action_in(f"{path}.mod") == "button(Keys.BTN_B)"
	window.backend.discard()
	wait_for(lambda: fake.profiles["a"] == str(path) and not Path(f"{path}.mod").exists())
	assert window.does("A") == "A"


def test_losing_the_connection_with_changes(setup):
	window, fake, user, installed = setup
	path = plug_game(window, fake, user)
	change_a(window)
	fake.profiles["a"] = str(path)  # a new daemon has forgotten the trial copy
	reconnect(window, fake, fake.shared_data)
	wait_for(lambda: fake.profiles["a"] == f"{path}.mod")
	assert window.does("A") == "Gamepad B"
	fake.stop()
	wait_for(lambda: not window.client.connected)
	assert window.backend.save()
	assert action_in(path) == "button(Keys.BTN_B)"
	wait_for(lambda: not Path(f"{path}.mod").exists())


def test_a_trial_copy_that_was_left_behind(setup):
	window, fake, user, installed = setup
	trial = user / "Game.sccprofile.mod"
	trial.write_text(TEXT.replace("KEY_A", "KEY_B"))
	fake.plug("a", profile=str(trial), **SC2)
	wait_for(lambda: opened(window) == "Game")
	assert "never saved" in window.text("notice")[0]
	assert window.does("A") == "A"
	assert trial.exists()  # not ours
	left = trial.read_text()
	change_a(window)
	change_a(window, "X")
	kept = user / "Game.sccprofile.mod.old"
	assert window.text("notice") == [f"Changes that were never saved were found, and kept in {kept}"]
	assert action_in(trial) == "button(Keys.BTN_X)"
	assert window.backend.save()
	wait_for(lambda: not trial.exists())
	assert kept.read_text() == left
	assert sorted(p.name for p in user.iterdir()) == ["Game.sccprofile", kept.name, "Other.sccprofile"]


def test_discarding_when_the_file_is_gone(setup):
	window, fake, user, installed = setup
	path = plug_game(window, fake, user)
	change_a(window)
	path.unlink()
	window.backend.discard()
	assert window.backend.opened is None
	assert "Cannot open" in window.text("notice")[0]


# -- showing what is used ---------------------------------------------------------


def config_of(user):
	return user.parent / "config.json"


def plug_watched(window, fake, user):
	config_of(user).write_text('{"enable_sniffing": true, "recent_max": 7}')
	fake.send("Reconfigured.")
	plug_game(window, fake, user)
	wait_for(lambda: fake.observed)


def test_turning_it_on_and_off(setup):
	window, fake, user, installed = setup
	config_of(user).write_text('{"recent_max": 7}')
	plug_game(window, fake, user)
	box = window.item("showInput")
	assert box.property("text") == "Show Input" and not box.property("checked")
	window.click(box)
	wait_for(lambda: fake.observed)
	assert box.property("checked")
	assert json.loads(config_of(user).read_text()) == {"recent_max": 7, "enable_sniffing": True}

	fake.use("a", "A", 1)
	fake.use("a", "STICK", 20000, 0)
	wait_for(lambda: window.backend.pressed == ["A"] and window.items("dot stick"))
	window.click(box)
	wait_for(lambda: not fake.observed)
	assert not box.property("checked")
	assert json.loads(config_of(user).read_text()) == {"recent_max": 7, "enable_sniffing": False}
	assert not window.backend.pressed and not window.item("controllerPicture").colours
	assert not window.items("dot stick") and not window.items("notice")


def test_picture_keeps_its_size(setup):
	"""Without a controller, without a daemon, and with the warning about Steam."""
	window, fake, user, installed = setup
	fake.plug("a", "ds5", flags=41, config="ds5-config.json", profile=f"{user}/Game.sccprofile")
	wait_for(lambda: window.items("controllerPicture") and window.backend.opened)

	def size():
		run_for(0.1)
		shown = window.item("controllerPicture").shown_rect()
		return round(shown.width()), round(shown.height())

	connected = size()
	assert window.item("showInput").property("enabled")
	fake.conflict("a")
	wait_for(lambda: window.items("conflict"))
	assert size() == connected
	assert window.item("profileChoice").width() >= 160
	fake.unplug("a")
	wait_for(lambda: window.items("noControllers"))
	assert size() == connected
	assert not window.item("showInput").property("enabled")
	fake.stop()
	wait_for(lambda: window.text("status"))
	assert size() == connected


def test_what_is_pressed_lights_up(setup):
	window, fake, user, installed = setup
	plug_watched(window, fake, user)
	picture, green = window.item("controllerPicture"), "#3cb860"
	for source, key in (
		("A", "A"),
		("RT", "trigger_right"),
		("LGRIP2", "LGRIP2"),
		("LPAD", "LPAD"),
		("STICKPRESS", "STICKPRESS"),
	):
		item = window.item(f"input {key}")
		before = item.property("face").name()
		fake.use("a", source, 1)
		wait_for(lambda: list(picture.colours.values()) == [green])
		assert item.property("face").name() != before
		fake.use("a", source, 0)
		wait_for(lambda: not picture.colours)
		assert item.property("face").name() == before


@pytest.mark.parametrize(
	("source", "key", "area"),
	[
		("STICK", "stick", "STICK"),
		("RSTICK", "rstick", "RSTICK"),
		("LEFT", "pad_left", "LPAD"),
		("RIGHT", "pad_right", "RPAD"),
		("DPAD", "dpad", "DPAD"),
	],
)
def test_a_ball_moves_inside_the_control(setup, source, key, area):
	window, fake, user, installed = setup
	plug_watched(window, fake, user)
	picture = window.item("controllerPicture")
	middle = picture.pointOf(key, [0, 0], 0)
	assert not window.items(f"dot {key}")
	for x, y in ((32767, 0), (-32767, 0), (0, 32767), (0, -32767)):
		fake.use("a", source, x, y)
		wait_for(lambda: window.backend.dots.get(key) == [x / 32768, y / 32768])
		ball = window.item(f"dot {key}")
		radius = ball.width() / 2
		moved = (ball.x() + radius - middle.x(), ball.y() + radius - middle.y())
		assert (moved[0] > 5) == (x > 0) and (moved[0] < -5) == (x < 0)
		assert (moved[1] < -5) == (y > 0) and (moved[1] > 5) == (y < 0)  # up is up
		assert picture.areaAt(ball.x() + radius, ball.y() + radius) == area
		assert not picture.colours  # it is not pressed
		assert window.item(f"input {key}").property("isTouched")
	fake.use("a", source, 0, 0)
	wait_for(lambda: not window.items(f"dot {key}"))


def test_a_ball_on_the_centre_touchpad(setup):
	"""The ball goes to the corner that the finger is in, and stays on the touchpad."""
	window, fake, user, installed = setup
	config_of(user).write_text('{"enable_sniffing": true}')
	fake.send("Reconfigured.")
	fake.plug("a", "ds5", flags=41, config="ds5-config.json", profile=f"{user}/Game.sccprofile")
	wait_for(lambda: fake.observed)
	picture = window.item("controllerPicture")
	wait_for(lambda: picture.picture)
	middle = picture.pointOf("cpad", [0, 0], 0)
	fake.use("a", "CPADTOUCH", 1)
	for x, y in ((-32768, 32767), (32767, 32767), (32767, -32768), (-32768, -32768), (0, 0)):
		fake.use("a", "CPAD", x, y)
		wait_for(lambda: window.backend.dots.get("cpad") == [x / 32768, y / 32768])
		ball = window.item("dot cpad")
		at = QPointF(ball.x() + ball.width() / 2, ball.y() + ball.width() / 2)
		if x or y:
			assert (at.x() < middle.x() - 40) == (x < 0) and (at.x() > middle.x() + 40) == (x > 0)
			assert (at.y() < middle.y() - 15) == (y > 0) and (at.y() > middle.y() + 15) == (y < 0)
		else:
			assert abs(at.x() - middle.x()) < 1 and abs(at.y() - middle.y()) < 1
		assert picture.areaAt(at.x(), at.y()) == "CPAD"
	fake.use("a", "CPADTOUCH", 0)
	fake.use("a", "CPAD", 0, 0)
	wait_for(lambda: not window.items("dot cpad"))
	run_for(0.05)
	assert not window.items("dot cpad")


def test_used_and_pointed_at_together(setup):
	window, fake, user, installed = setup
	plug_watched(window, fake, user)
	picture = window.item("controllerPicture")
	QTest.mouseMove(window.root, picture.mapToScene(window.point_of(picture, "B")).toPoint())
	fake.use("a", "A", 1)
	wait_for(lambda: picture.colours.keys() == {"A", "B"})
	assert picture.colours["A"] == "#3cb860" != picture.colours["B"]
	fake.use("a", "B", 1)
	wait_for(lambda: picture.colours["B"] == "#3cb860")


def test_movements_do_not_draw_the_picture_again(setup):
	window, fake, user, installed = setup
	plug_watched(window, fake, user)
	changes = []
	window.item("controllerPicture").coloursChanged.connect(lambda: changes.append(1))
	for n in range(200):
		fake.use("a", "STICK", 10000 + 100 * n, 5000)
	wait_for(lambda: window.backend.dots.get("stick") == [29900 / 32768, 5000 / 32768])
	assert not changes


def test_only_the_chosen_controller_is_observed(setup):
	window, fake, user, installed = setup
	plug_watched(window, fake, user)
	fake.plug("b", "ds5", flags=41, config="ds5-config.json", profile=f"{user}/Game.sccprofile")
	wait_for(lambda: len(window.backend.controllers) == 2)
	fake.use("a", "A", 1)
	wait_for(lambda: window.backend.pressed == ["A"])
	window.backend.selectController("b")
	assert not window.backend.pressed
	run_for(0.1)
	[observed] = fake.observed.values()
	assert {controller for controller, _ in observed} == {"b"}
	fake.unplug("b")
	run_for(0.1)
	[observed] = fake.observed.values()
	assert {controller for controller, _ in observed} == {"a"}
	fake.unplug("a")
	wait_for(lambda: not fake.observed)
	assert not window.items("notice")


def test_nothing_is_observed_that_is_not_shown(setup):
	window, fake, user, installed = setup
	plug_watched(window, fake, user)
	window.click(window.item("settingsButton"))
	wait_for(lambda: not fake.observed)
	run_for(0.6)
	window.click(window.item("backButton"))
	wait_for(lambda: fake.observed)
	window.root.close()
	wait_for(lambda: not fake.observed)


def test_observing_again_after_a_reconnection(setup):
	window, fake, user, installed = setup
	plug_watched(window, fake, user)
	fake.use("a", "A", 1)
	wait_for(lambda: window.backend.pressed)
	fake.stop()
	wait_for(lambda: not window.client.connected)
	assert not window.backend.pressed
	fake.start()
	wait_for(lambda: fake.observed)
	fake.use("a", "B", 1)
	wait_for(lambda: window.backend.pressed == ["B"])
	assert not window.items("notice")


def test_another_program_changes_the_setting(setup):
	window, fake, user, installed = setup
	plug_game(window, fake, user)
	config_of(user).write_text('{"enable_sniffing": true}')
	fake.send("Reconfigured.")
	wait_for(lambda: fake.observed)
	config_of(user).write_text('{"enable_sniffing": false}')
	fake.send("Reconfigured.")
	wait_for(lambda: not fake.observed)
	assert window.text("notice") == []


def test_damaged_config_is_explained(setup):
	window, fake, user, installed = setup
	plug_game(window, fake, user)
	config_of(user).write_text("{,}")
	window.backend.setSniffing(True)
	assert "Cannot read" in window.text("notice")[0]
	assert not window.backend.sniffing
