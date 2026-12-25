// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Frame {
	id: card

	required property var backend
	required property var controller
	signal settingsRequested()

	ColumnLayout {
		anchors.fill: parent

		RowLayout {
			ColumnLayout {
				Label {
					objectName: "controllerName"
					Layout.fillWidth: true
					text: card.controller.name
					textFormat: Text.PlainText
					font.bold: true
					elide: Text.ElideRight
				}
				Label {
					Layout.fillWidth: true
					text: card.controller.controllerId
					textFormat: Text.PlainText
					opacity: 0.7
					elide: Text.ElideRight
				}
			}
			Button {
				objectName: "settingsButton"
				text: qsTr("Settings")
				onClicked: card.settingsRequested()
			}
		}

		Label {
			objectName: "profileInUse"
			Layout.fillWidth: true
			text: card.controller.profilePath === ""
				? qsTr("Profile in use: unknown")
				: qsTr("Profile in use: %1").arg(card.controller.profileName)
			textFormat: Text.PlainText
			wrapMode: Text.Wrap
		}

		RowLayout {
			ComboBox {
				id: choice
				objectName: "profileChoice"
				Layout.fillWidth: true

				// What the daemon uses, or nothing if that is not in the list
				function indexInUse() {
					return card.backend.profiles.findIndex(p => p.path === card.controller.profilePath)
				}
				function showInUse() {
					currentIndex = Qt.binding(indexInUse)
				}

				model: card.backend.profiles
				textRole: "label"
				currentIndex: indexInUse()
				displayText: currentIndex < 0 ? qsTr("Choose a profile") : currentText
				wheelEnabled: false
				Accessible.name: qsTr("Profile")

				// Picking an entry and replacing the model both set currentIndex.
				// It has to go on showing what the daemon says.
				onModelChanged: showInUse()
				onActivated: index => {
					if (index < 0)
						return // Enter was pressed with nothing selected
					const target = card.backend.profiles[index].target
					showInUse()
					card.backend.chooseProfile(card.controller.controllerId, target)
				}
			}
			Button {
				objectName: "openInUseButton"
				text: qsTr("Open")
				enabled: card.controller.profilePath !== ""
				onClicked: card.backend.openPath(card.controller.profilePath)
			}
		}
	}
}
