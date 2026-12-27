# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Start the program: `python3 -m sccqt`, or `sccqt` when installed.

Clean-room: written with no reference to the implementation in `scc_cc`.
"""

import signal
import sys
from pathlib import Path


def main() -> int:
	"""Show the window until it is closed."""
	try:
		from PySide6.QtCore import QUrl
		from PySide6.QtGui import QGuiApplication, QIcon
		from PySide6.QtQml import QQmlApplicationEngine
		from PySide6.QtSvg import QSvgRenderer  # noqa: F401  needed for the pictures
	except ImportError as exc:
		print(f"sccqt needs PySide6, Qt's bindings for Python: {exc}", file=sys.stderr)
		return 1
	from .backend import Backend
	from .client import DaemonClient
	from .looks import find_images
	from .picture import register
	from .profiles import socket_path

	signal.signal(signal.SIGINT, signal.SIG_DFL)  # let Ctrl+C in a terminal end it
	app = QGuiApplication(sys.argv)
	app.setApplicationName("sccqt")
	app.setApplicationDisplayName("SC Controller CC (Qt preview)")
	if images := find_images(""):
		app.setWindowIcon(QIcon(str(images / "sc-controller-cc.svg")))

	client = DaemonClient(socket_path())
	backend = Backend(client)
	register()
	engine = QQmlApplicationEngine()
	engine.setInitialProperties({"backend": backend})
	engine.load(QUrl.fromLocalFile(str(Path(__file__).parent / "Main.qml")))
	if not engine.rootObjects():
		return 1  # Qt has printed why
	client.start()
	result = app.exec()
	del engine  # before what its window refers to
	return result


if __name__ == "__main__":
	sys.exit(main())
