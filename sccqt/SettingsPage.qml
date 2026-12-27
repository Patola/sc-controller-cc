// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Page {
	id: page

	required property var controller
	signal closed()

	header: ToolBar {
		RowLayout {
			anchors.fill: parent
			ToolButton {
				objectName: "backButton"
				text: qsTr("Back")
				icon.name: "go-previous"
				onClicked: page.closed()
			}
			Label {
				objectName: "settingsTitle"
				Layout.fillWidth: true
				text: page.controller ? qsTr("Settings of %1").arg(page.controller.name) : ""
				textFormat: Text.PlainText
				font.bold: true
				elide: Text.ElideRight
			}
		}
	}

	Label {
		anchors.fill: parent
		anchors.margins: 16
		text: qsTr("There is nothing to set here yet. The light, turning off when idle and the other settings of this controller will be on this page.")
		wrapMode: Text.Wrap
	}
}
