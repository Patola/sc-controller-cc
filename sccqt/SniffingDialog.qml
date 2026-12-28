// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Explains what showing the input needs, before it is turned on
Dialog {
	id: dialog

	required property var backend

	parent: Overlay.overlay
	anchors.centerIn: parent
	width: Math.min(480, parent ? parent.width - 32 : 480)
	modal: true
	leftPadding: 12
	rightPadding: 12
	title: qsTr("Show what you press?")

	contentItem: ColumnLayout {
		Label {
			objectName: "sniffingText"
			Layout.fillWidth: true
			text: qsTr("For this, the daemon has to tell programs what you do on the controller. While it is on, every program that you run can ask for that, including what you type with the controller.\n\nIt stays on when this window is closed, until you turn it off with the same button.")
			wrapMode: Text.Wrap
		}
	}

	footer: DialogButtonBox {
		Button {
			objectName: "allowSniffing"
			text: qsTr("Turn on")
			icon.name: "dialog-ok-apply"
			DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
			onClicked: {
				dialog.close()
				dialog.backend.setSniffing(true)
			}
		}
		Button {
			objectName: "refuseSniffing"
			text: qsTr("Cancel")
			icon.name: "dialog-cancel"
			DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
		}
	}
}
