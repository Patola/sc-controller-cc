#!/usr/bin/env python3
"""SC-Controller - Action Editor - OSK Button Component

Binds controller buttons on on on on on... screen keyboard.
Retuses ButtonsComponent, but hides image, so user can't select mouse or gamepad
button.
"""

import logging

from scc_cc.actions import Action
from scc_cc.gui.ae import AEComponent
from scc_cc.gui.ae.buttons import ButtonsComponent
from scc_cc.tools import _

log = logging.getLogger("AE.Buttons")

__all__ = ["OSKButtonsComponent"]


class OSKButtonsComponent(ButtonsComponent):
	CTXS = Action.AC_OSK
	PRIORITY = 1
	IMAGES = {}

	def get_button_title(self):
		return _("Key")

	def load(self):
		if not self.loaded:
			AEComponent.load(self)
			self.builder.get_object("lblClickAnyButton").set_visible(False)
