// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Dialog {
	id: dialog

	required property var backend
	property bool replaces: false
	property string problem: ""
	signal saved()

	function save() {
		problem = backend.saveAs(nameField.text, replaces)
		if (problem === "") {
			close()
			saved()
		}
	}

	parent: Overlay.overlay
	anchors.centerIn: parent
	width: Math.min(400, parent ? parent.width - 32 : 400)
	modal: true
	title: qsTr("Save the profile as")

	onAboutToShow: {
		problem = ""
		nameField.text = backend.opened ? backend.opened.name : ""
		replaces = backend.nameTaken(nameField.text)
		nameField.selectAll()
		nameField.forceActiveFocus()
	}

	contentItem: ColumnLayout {
		TextField {
			id: nameField
			objectName: "nameField"
			Layout.fillWidth: true
			Accessible.name: qsTr("Name of the profile")
			onTextChanged: {
				dialog.problem = ""
				dialog.replaces = dialog.backend.nameTaken(text)
			}
			onAccepted: dialog.save()
		}
		Label {
			objectName: "saveAsMessage"
			Layout.fillWidth: true
			text: dialog.problem !== "" ? dialog.problem
				: dialog.replaces ? qsTr("You already have a profile with this name. It will be replaced.")
				: qsTr("It is saved with your own profiles.")
			textFormat: Text.PlainText
			wrapMode: Text.Wrap
		}
	}

	footer: DialogButtonBox {
		Button {
			objectName: "confirmSaveAs"
			text: dialog.replaces ? qsTr("Replace") : qsTr("Save")
			icon.name: "document-save"
			DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
			onClicked: dialog.save()
		}
		Button {
			text: qsTr("Cancel")
			icon.name: "dialog-cancel"
			DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
		}
	}
}
