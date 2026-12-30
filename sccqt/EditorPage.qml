// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs
import QtQuick.Layouts

Page {
	id: page

	required property var backend
	readonly property var profile: backend.opened
	readonly property bool hasProfile: Boolean(profile)
	readonly property var controller: backend.current
	signal settingsRequested(var controller)

	// Does something that would lose changes, after asking about them
	function guard(action) {
		unsavedDialog.guard(action)
	}

	// Of the row to choose in, and of the message in its place without a
	// controller, so that the picture has the same size
	readonly property int choicesHeight: 44

	// What to call a controller, so that two of the same kind can be told apart
	function nameOf(controller) {
		return backend.controllers.filter(c => c.name === controller.name).length > 1
			? qsTr("%1 (%2)").arg(controller.name).arg(controller.controllerId) : controller.name
	}

	// For a text with markup
	function escaped(text) {
		return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
	}

	header: ToolBar {
		RowLayout {
			anchors.fill: parent
			anchors.leftMargin: 8
			anchors.rightMargin: 8

			ToolButton {
				objectName: "undoButton"
				text: qsTr("Undo")
				icon.name: "edit-undo"
				enabled: page.hasProfile && page.profile.canUndo
				onClicked: page.backend.undo()
			}
			ToolButton {
				objectName: "redoButton"
				text: qsTr("Redo")
				icon.name: "edit-redo"
				enabled: page.hasProfile && page.profile.canRedo
				onClicked: page.backend.redo()
			}
			Label {
				objectName: "openedName"
				Layout.fillWidth: true
				text: !page.hasProfile ? qsTr("No profile is open.")
					: page.profile.modified ? qsTr("%1 (changed, not saved)").arg(page.profile.name) : page.profile.name
				textFormat: Text.PlainText
				font.bold: page.hasProfile
				horizontalAlignment: Text.AlignHCenter
				elide: Text.ElideMiddle
			}
			ToolButton {
				text: qsTr("Open file…")
				icon.name: "document-open"
				icon.color: "#f0a030"
				onClicked: page.guard(() => openDialog.open())
			}
			ToolButton {
				objectName: "saveButton"
				text: qsTr("Save")
				icon.name: "document-save"
				icon.color: enabled && page.profile.modified ? palette.highlight : palette.buttonText
				enabled: page.hasProfile && !page.profile.installed
				onClicked: page.backend.save()
			}
			ToolButton {
				objectName: "saveAsButton"
				text: qsTr("Save as…")
				icon.name: "document-save-as"
				icon.color: enabled && page.profile.modified ? palette.highlight : palette.buttonText
				enabled: page.hasProfile
				onClicked: {
					saveAsDialog.next = null
					saveAsDialog.open()
				}
			}
		}
	}

	ColumnLayout {
		anchors.fill: parent
		anchors.margins: 12
		spacing: 8

		RowLayout {
			visible: page.controller !== null
			Layout.minimumHeight: page.choicesHeight
			spacing: 8
			ComboBox {
				id: controllerChoice
				objectName: "controllerChoice"
				Layout.preferredWidth: 260
				visible: controllers.length > 1

				readonly property var controllers: page.backend.controllers
				function indexInUse() {
					return controllers.indexOf(page.controller)
				}
				function showInUse() {
					currentIndex = Qt.binding(indexInUse)
				}

				model: controllers.map(page.nameOf)
				currentIndex: indexInUse()
				wheelEnabled: false
				Accessible.name: qsTr("Controller")
				delegate: ItemDelegate {
					required property int index
					required property string modelData
					width: ListView.view ? ListView.view.width : implicitWidth
					text: modelData
					icon.source: controllerChoice.controllers[index]?.icon ?? ""
					icon.color: "transparent" // its own colours
					icon.width: 28
					icon.height: 28
					highlighted: controllerChoice.highlightedIndex === index
				}
				onModelChanged: showInUse()
				onActivated: index => {
					showInUse()
					if (index < 0 || controllers[index] === page.controller)
						return
					const id = controllers[index].controllerId
					page.guard(() => page.backend.selectController(id))
				}
			}
			ComboBox {
				id: choice
				objectName: "profileChoice"
				Layout.fillWidth: true
				// With a warning beside it, only wide where that leaves enough for two lines
				readonly property real widthBesideWarning: Math.max(160, page.width * 0.4 - 240)
				Layout.minimumWidth: warnings.visible ? widthBesideWarning : 160
				Layout.maximumWidth: warnings.visible ? widthBesideWarning : Number.POSITIVE_INFINITY

				// What the daemon uses, or nothing if that is not in the list
				function indexInUse() {
					return page.backend.profiles.findIndex(p => p.path === page.backend.pathInUse)
				}
				function showInUse() {
					currentIndex = Qt.binding(indexInUse)
				}

				model: page.backend.profiles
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
					const target = page.backend.profiles[index].target
					showInUse()
					page.guard(() => page.backend.chooseProfile(target))
				}
			}
			// Beside the profile and not below it, so that the picture keeps its size
			ColumnLayout {
				id: warnings
				visible: page.backend.controllers.some(c => c.conflict !== "")
				Layout.fillWidth: true
				spacing: 4
				Repeater {
					model: page.backend.controllers
					RowLayout {
						id: warning
						required property var modelData
						readonly property string which: page.backend.controllers.length > 1 ? page.nameOf(modelData) : qsTr("this controller")
						visible: modelData.conflict !== ""
						spacing: 8
						Rectangle {
							Layout.fillHeight: true
							implicitWidth: 4
							radius: 2
							color: "#f0a030"
						}
						Label {
							id: conflictText
							objectName: "conflict"
							Layout.fillWidth: true
							readonly property bool isSteam: warning.modelData.conflict === "steam"
							text: isSteam
								? qsTr("Steam is also using %1, so the touchpad moves the pointer and clicks, whatever the profile says. Quit Steam, or <a href=\"%2\">start it so that it ignores the controller</a>.")
									.arg(page.escaped(warning.which)).arg("https://github.com/Patola/sc-controller-cc#keep-steam-away-from-playstation-controllers")
								: qsTr("Another program is also using %1, so it may not do what the profile says: %2").arg(warning.which).arg(warning.modelData.conflict)
							textFormat: isSteam ? Text.StyledText : Text.PlainText
							wrapMode: Text.Wrap
							linkColor: palette.link
							onLinkActivated: link => Qt.openUrlExternally(link)
							HoverHandler {
								cursorShape: conflictText.hoveredLink !== "" ? Qt.PointingHandCursor : Qt.ArrowCursor
							}
						}
						ToolButton {
							objectName: "dismissConflict"
							text: qsTr("Dismiss")
							onClicked: warning.modelData.dismissConflict()
						}
					}
				}
			}
			Button {
				objectName: "settingsButton"
				text: qsTr("Controller settings")
				icon.source: page.controller ? page.controller.icon : ""
				icon.color: "transparent" // its own colours
				icon.width: 28
				icon.height: 28
				onClicked: page.settingsRequested(page.controller)
			}
		}
		Label {
			objectName: "status"
			Layout.fillWidth: true
			Layout.minimumHeight: page.choicesHeight
			verticalAlignment: Text.AlignVCenter
			visible: !page.backend.connected
			text: page.backend.status + "\n" + qsTr("To start it, run “scc-cc-daemon start”. This window connects by itself.")
			textFormat: Text.PlainText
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
		Label {
			objectName: "noControllers"
			Layout.fillWidth: true
			Layout.minimumHeight: page.choicesHeight
			verticalAlignment: Text.AlignVCenter
			visible: page.backend.connected && page.backend.controllers.length === 0
			text: qsTr("No controller is connected.")
			wrapMode: Text.Wrap
		}
		RowLayout {
			visible: page.backend.usage !== ""
			Label {
				objectName: "usage"
				Layout.fillWidth: true
				text: page.backend.usage
				textFormat: Text.PlainText
				wrapMode: Text.Wrap
			}
			Button {
				objectName: "openInUseButton"
				text: qsTr("Open that one")
				onClicked: page.guard(() => page.backend.openInUse())
			}
		}
		Label {
			objectName: "installedHint"
			Layout.fillWidth: true
			visible: page.hasProfile && page.profile.installed && page.profile.modified
			text: qsTr("This profile came with the program. To keep the changes, use “Save as”.")
			wrapMode: Text.Wrap
		}
		ControllerView {
			objectName: "controllerView"
			Layout.fillWidth: true
			Layout.fillHeight: true
			backend: page.backend
		}
	}

	ActionDialog {
		objectName: "actionDialog"
		backend: page.backend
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
		property var next: null
		backend: page.backend
		onSaved: {
			const action = next
			next = null
			if (action)
				action()
		}
	}
	UnsavedDialog {
		id: unsavedDialog
		objectName: "unsavedDialog"
		backend: page.backend
		onSaveAsRequested: {
			saveAsDialog.next = next
			saveAsDialog.open()
		}
	}

	Shortcut {
		sequences: [StandardKey.Undo]
		enabled: page.hasProfile && page.profile.canUndo && page.backend.editor === null
		onActivated: page.backend.undo()
	}
	Shortcut {
		sequences: [StandardKey.Redo]
		enabled: page.hasProfile && page.profile.canRedo && page.backend.editor === null
		onActivated: page.backend.redo()
	}
	Shortcut {
		sequences: [StandardKey.Save]
		enabled: page.hasProfile && !page.profile.installed && page.backend.editor === null
		onActivated: page.backend.save()
	}
}
