#!/usr/bin/env python3
"""SC-Controller - Action Editor - On Screen Keyboard Action Component

Assigns actions from scc_cc.osd.osk_actions
"""

import logging

from scc_cc.actions import Action, ButtonAction, NoAction
from scc_cc.constants import LEFT
from scc_cc.gui.ae import AEComponent
from scc_cc.gui.parser import GuiActionParser
from scc_cc.osd.osk_actions import CloseOSKAction, MoveOSKAction, OSKAction, OSKCursorAction, OSKPressAction
from scc_cc.tools import _
from scc_cc.uinput import Keys

log = logging.getLogger("AE.SA")

__all__ = ["OSKActionComponent"]


class OSKActionComponent(AEComponent):
	GLADE = "ae/osk_action.glade"
	NAME = "osk_action"
	CTXS = Action.AC_OSK
	PRIORITY = 2

	def __init__(self, app, editor):
		AEComponent.__init__(self, app, editor)
		self._recursing = False

	def set_action(self, mode, action):
		cb = self.builder.get_object("cbActionType")
		if isinstance(action, CloseOSKAction):
			self.set_cb(cb, "OSK.close()")
		elif isinstance(action, OSKCursorAction) and action.side == LEFT:
			self.set_cb(cb, "OSK.cursor(LEFT)")
		elif isinstance(action, OSKCursorAction):  # and action.side == RIGHT:
			self.set_cb(cb, "OSK.cursor(RIGHT)")
		elif isinstance(action, OSKPressAction) and action.side == LEFT:
			self.set_cb(cb, "OSK.press(LEFT)")
		elif isinstance(action, OSKPressAction):  # and action.side == RIGHT:
			self.set_cb(cb, "OSK.press(RIGHT)")
		elif isinstance(action, MoveOSKAction):
			self.set_cb(cb, "OSK.move()")
		elif isinstance(action, ButtonAction) and action.button == Keys.BTN_LEFT:
			self.set_cb(cb, "button(Keys.BTN_LEFT)")
		elif isinstance(action, ButtonAction) and action.button == Keys.BTN_RIGHT:
			self.set_cb(cb, "button(Keys.BTN_RIGHT)")
		elif isinstance(action, NoAction):
			self.set_cb(cb, "None")
		else:
			# Bound to something this page has no entry for, such as a key
			cb.set_active(-1)

	def get_button_title(self):
		return _("On-Screen Keyboard")

	def handles(self, mode, action):
		if isinstance(action, ButtonAction):
			return action.button in (Keys.BTN_LEFT, Keys.BTN_RIGHT)
		return isinstance(action, (NoAction, OSKAction, OSKCursorAction))

	def on_cbActionType_changed(self, *a):
		cbActionType = self.builder.get_object("cbActionType")
		if self._recursing or cbActionType.get_active_iter() is None:
			# Just set_action showing the action that is already there
			return
		key = cbActionType.get_model().get_value(cbActionType.get_active_iter(), 0)
		self.editor.set_action(GuiActionParser().restart(key).parse())
