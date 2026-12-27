// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Asks what to do with changes that are not saved, before they would be lost.
Dialog {
	id: dialog

	required property var backend
	property var next: null // what to do when the changes are saved or dropped
	signal saveAsRequested()

	// Does something now, or after the user has decided
	function guard(action) {
		if (backend.opened && backend.opened.modified) {
			next = action
			open()
		} else {
			action()
		}
	}
	function proceed() {
		const action = next
		next = null
		close()
		if (action)
			action()
	}

	parent: Overlay.overlay
	anchors.centerIn: parent
	width: Math.min(440, parent ? parent.width - 32 : 440)
	modal: true
	leftPadding: 12
	rightPadding: 12
	title: qsTr("Changes that are not saved")

	contentItem: Label {
		text: dialog.backend.opened ? qsTr("Save the changes to “%1”?").arg(dialog.backend.opened.name) : ""
		textFormat: Text.PlainText
		wrapMode: Text.Wrap
	}

	footer: DialogButtonBox {
		Button {
			objectName: "saveChanges"
			readonly property bool copies: Boolean(dialog.backend.opened) && dialog.backend.opened.installed
			text: copies ? qsTr("Save as…") : qsTr("Save")
			icon.name: "document-save"
			DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
			onClicked: {
				if (copies) {
					dialog.close()
					dialog.saveAsRequested() // the page goes on with `next` after that
				} else if (dialog.backend.save()) {
					dialog.proceed()
				} else {
					dialog.close()
				}
			}
		}
		Button {
			objectName: "dropChanges"
			text: qsTr("Do not save")
			icon.name: "edit-delete"
			DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
			onClicked: {
				dialog.backend.discard()
				dialog.proceed()
			}
		}
		Button {
			objectName: "keepEditing"
			text: qsTr("Cancel")
			icon.name: "dialog-cancel"
			DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
		}
	}
}
