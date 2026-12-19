#!/usr/bin/env python3
"""Installation script for everything that could not be migrated to pyproject.toml so far."""

import glob

from setuptools import Extension, setup

data_files = [
	("share/scc-cc/glade", glob.glob("glade/*.glade")),
	("share/scc-cc/glade/ae", glob.glob("glade/ae/*.glade")),
	("share/scc-cc/images", glob.glob("images/*.svg")),
	("share/scc-cc/images", glob.glob("images/*.json")),
	("share/scc-cc/images/button-images", glob.glob("images/button-images/*.svg")),
	("share/scc-cc/images/button-images", glob.glob("images/button-images/*.json")),
	("share/scc-cc/images/controller-icons", glob.glob("images/controller-icons/*.svg")),
	("share/scc-cc/images/controller-images", glob.glob("images/controller-images/*.svg")),
	("share/icons/hicolor/16x16/status", glob.glob("images/16x16/status/*.png")),
	("share/icons/hicolor/24x24/status", glob.glob("images/24x24/status/*.png")),
	("share/icons/hicolor/256x256/status", glob.glob("images/256x256/status/*.png")),
	("share/scc-cc/default_profiles", glob.glob("default_profiles/*.sccprofile")),
	("share/scc-cc/default_profiles", glob.glob("default_profiles/.*.sccprofile")),
	("share/scc-cc/default_menus", glob.glob("default_menus/*.menu")),
	("share/scc-cc/default_menus", glob.glob("default_menus/.*.menu")),
	("share/scc-cc/osd-styles", glob.glob("osd-styles/*.json")),
	("share/scc-cc/osd-styles", glob.glob("osd-styles/*.css")),
	("share/scc-cc/", ["gamecontrollerdb.txt"]),
	# The modern location a desktop looks in for an Icon= name. pixmaps is a
	# legacy fallback that most implementations still search, but relying on
	# it alone left the window with an unresolvable icon on Wayland.
	("share/icons/hicolor/scalable/apps", ["images/sc-controller-cc.svg"]),
	("share/pixmaps", ["images/sc-controller-cc.svg"]),
	("share/mime/packages", ["scc-cc-mime-types.xml"]),
	("share/applications", ["scripts/sc-controller-cc.desktop"]),
	("lib/udev/rules.d", glob.glob("scripts/*.rules")),
] + [  # menu icons subfolders
	("share/scc-cc/images/menu-icons/" + x.split("/")[-1], [x + "/LICENSES"] + glob.glob(x + "/*.png"))
	for x in glob.glob("images/menu-icons/*")
] + [  # per-controller icon override dirs: images/<background>/*.svg (e.g. sc2, deck)
	("share/scc-cc/images/" + d.split("/")[-1], glob.glob(d + "/*.svg"))
	for d in (p.rstrip("/") for p in glob.glob("images/*/"))
	if d.split("/")[-1] not in (
		"button-images", "controller-icons", "controller-images",
		"16x16", "24x24", "256x256", "menu-icons")
	and glob.glob(d + "/*.svg")
]

extensions = [
	Extension("libuinput", sources=["scc_cc/uinput.c"]),
	Extension("libcemuhook", sources=["scc_cc/cemuhook_server.c"], libraries=["z"], define_macros=[("PYTHON", "1")]),
	Extension("libhiddrv", sources=["scc_cc/drivers/hiddrv.c"]),
	Extension("libsc_by_bt", sources=["scc_cc/drivers/sc_by_bt.c"]),
	Extension("libremotepad", sources=["scc_cc/drivers/remotepad_controller.c"]),
]

setup(
	ext_modules=extensions,
	data_files=data_files,
)
