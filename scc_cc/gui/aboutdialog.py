"""SC-Controller - About dialog."""

from scc_cc.gui.editor import Editor


class AboutDialog(Editor):
	"""Standard looking about dialog."""

	GLADE = "about.glade"

	def __init__(self, app) -> None:
		self.app = app
		self.setup_widgets()

	def setup_widgets(self) -> None:
		"""Setup widgets and get and set app version in the About.

		TODO - We can get a mismatch like this and version won't be set then, why?:
			location:     /usr/lib/python3.12/site-packages
			scc.__file__: /home/user/sc-controller/scc/__init__.py
		"""
		Editor.setup_widgets(self)

		app_ver = "(unknown version)"
		import importlib.metadata
		import importlib.resources

		import scc_cc

		# From constants, not a literal: this drifted from pyproject's name
		# once already and only showed up as a missing version in the About box.
		from scc_cc.constants import DAEMON_VERSION
		sccontroller_version = DAEMON_VERSION
		sccontroller_module = importlib.resources.files("scc_cc")
		if sccontroller_module is not None:
			if scc_cc.__file__.startswith(str(sccontroller_module)):
				app_ver = "v" + sccontroller_version

			else:
				print(
					"Could not get version, locations possibly could not match.",
					f"scc_cc.__file__:{scc_cc.__file__}",
					f"sccontroller_module: {sccontroller_module}",
					f"sccontroller_version: {sccontroller_version}",
				)
		# Display version in UI
		self.builder.get_object("lblVersion").set_label(app_ver)

	def show(self, modal_for) -> None:
		if modal_for:
			self.window.set_transient_for(modal_for)
			self.window.set_modal(True)
		self.window.show()

	def on_dialog_response(self, *a) -> None:
		self.close()
