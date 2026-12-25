// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

Page {
	id: page

	required property var backend
	signal settingsRequested(var controller)

	ScrollView {
		id: scroll
		anchors.fill: parent
		contentWidth: availableWidth

		ColumnLayout {
			x: 16
			width: scroll.availableWidth - 32
			spacing: 12

			Label {
				objectName: "status"
				Layout.fillWidth: true
				Layout.topMargin: 16
				text: page.backend.status
				textFormat: Text.PlainText
				font.bold: true
				wrapMode: Text.Wrap
			}
			Label {
				Layout.fillWidth: true
				visible: !page.backend.connected
				text: qsTr("To start it, run “scc-cc-daemon start”. This window connects by itself.")
				wrapMode: Text.Wrap
			}
			Repeater {
				model: page.backend.daemonErrors
				Label {
					required property string modelData
					objectName: "daemonError"
					Layout.fillWidth: true
					text: qsTr("Problem: %1").arg(modelData)
					textFormat: Text.PlainText
					wrapMode: Text.Wrap
				}
			}

			Heading { text: qsTr("Controllers") }
			Label {
				objectName: "noControllers"
				Layout.fillWidth: true
				visible: page.backend.connected && page.backend.controllers.length === 0
				text: qsTr("No controller is connected.")
				wrapMode: Text.Wrap
			}
			Repeater {
				model: page.backend.controllers
				ControllerCard {
					required property var modelData
					Layout.fillWidth: true
					backend: page.backend
					controller: modelData
					onSettingsRequested: page.settingsRequested(controller)
				}
			}

			Heading { text: qsTr("Profile file") }
			OpenedProfile {
				Layout.fillWidth: true
				Layout.bottomMargin: 16
				backend: page.backend
				onOpenRequested: openDialog.open()
				onSaveAsRequested: saveAsDialog.open()
			}
		}
	}

	FileDialog {
		id: openDialog
		title: qsTr("Open a profile")
		nameFilters: [qsTr("Profiles (*.sccprofile)"), qsTr("All files (*)")]
		onAccepted: page.backend.openUrl(selectedFile)
	}

	SaveAsDialog {
		id: saveAsDialog
		objectName: "saveAsDialog"
		backend: page.backend
	}

	component Heading: Label {
		Layout.topMargin: 12
		font.bold: true
		font.pointSize: Qt.application.font.pointSize * 1.3
	}
}
