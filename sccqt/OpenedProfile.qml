// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Frame {
	id: frame

	required property var backend
	readonly property var profile: backend.opened
	readonly property bool hasProfile: Boolean(profile)
	signal openRequested()
	signal saveAsRequested()

	ColumnLayout {
		anchors.fill: parent

		Label {
			objectName: "openedName"
			Layout.fillWidth: true
			text: frame.hasProfile ? frame.profile.name : qsTr("No profile is open.")
			textFormat: Text.PlainText
			font.bold: frame.hasProfile
			wrapMode: Text.Wrap
		}
		Label {
			Layout.fillWidth: true
			visible: frame.hasProfile
			text: frame.hasProfile ? frame.profile.path : ""
			textFormat: Text.PlainText
			opacity: 0.7
			wrapMode: Text.WrapAnywhere
		}
		Label {
			Layout.fillWidth: true
			visible: text !== ""
			text: frame.hasProfile ? frame.profile.description : ""
			textFormat: Text.PlainText
			wrapMode: Text.Wrap
		}
		Label {
			objectName: "openedSummary"
			Layout.fillWidth: true
			visible: frame.hasProfile
			text: frame.hasProfile
				? qsTr("Buttons: %1. Sticks, pads, triggers and gyro: %2. Menus: %3.")
					.arg(frame.profile.buttons).arg(frame.profile.inputs).arg(frame.profile.menus)
				: ""
			wrapMode: Text.Wrap
		}
		Label {
			Layout.fillWidth: true
			visible: frame.hasProfile && frame.profile.installed
			text: qsTr("This profile came with the program. Use “Save as” to make your own copy.")
			wrapMode: Text.Wrap
		}
		RowLayout {
			Button {
				text: qsTr("Open file…")
				onClicked: frame.openRequested()
			}
			Item { Layout.fillWidth: true }
			Button {
				objectName: "saveButton"
				text: qsTr("Save")
				enabled: frame.hasProfile && !frame.profile.installed
				onClicked: frame.backend.save()
			}
			Button {
				objectName: "saveAsButton"
				text: qsTr("Save as…")
				enabled: frame.hasProfile
				onClicked: frame.saveAsRequested()
			}
		}
	}
}
