// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import sccqt

// Edits what one input does. Only OK changes the profile.
Dialog {
	id: dialog

	required property var backend
	readonly property var editor: backend.editor
	readonly property bool chooses: editor !== null && editor.isButton
	property bool grabbing: false
	property bool grabFailed: false

	parent: Overlay.overlay
	anchors.centerIn: parent
	width: Math.min(620, parent ? parent.width - 32 : 620)
	height: Math.min(implicitHeight, parent ? parent.height - 32 : implicitHeight)
	modal: true
	leftPadding: 12
	rightPadding: 12
	focus: true
	closePolicy: Popup.CloseOnEscape
	title: editor ? qsTr("Edit what this does: %1").arg(editor.label) : ""

	function apply() {
		if (backend.applyEdit())
			close()
	}

	// Takes the text from the binding. The field must not report that as typing.
	function showText() {
		if (!editor)
			return
		textArea.loading = true
		if (textArea.text !== editor.text)
			textArea.text = editor.text
		if (nameField.text !== editor.name)
			nameField.text = editor.name
		textArea.loading = false
	}

	onEditorChanged: {
		grabbing = grabFailed = false
		showText()
		if (editor)
			open()
		else
			close()
	}
	onClosed: backend.cancelEdit()

	Connections {
		target: dialog.editor
		function onChanged() { dialog.showText() }
	}

	contentItem: ScrollView {
		id: scroll
		contentWidth: availableWidth

		ColumnLayout {
			width: scroll.availableWidth
			spacing: 8

			Label {
				objectName: "editorNow"
				Layout.fillWidth: true
				text: dialog.editor ? qsTr("Now: %1").arg(dialog.editor.now) : ""
				textFormat: Text.PlainText
				wrapMode: Text.Wrap
			}
			Label {
				objectName: "replaceHint"
				Layout.fillWidth: true
				visible: dialog.chooses && !dialog.editor.isKeys
				text: qsTr("This does more than the picture can show, so nothing is marked there. Choosing something replaces it.")
				wrapMode: Text.Wrap
			}
			Rectangle {
				Layout.fillWidth: true
				Layout.preferredHeight: outputs.width / outputs.aspect + 16
				visible: dialog.chooses && outputs.loaded
				radius: 6
				color: "#ececec" // it is hard to see on a dark background

				Picture {
					id: outputs
					objectName: "outputsPicture"
					property string pointed: ""
					x: 8
					y: 8
					width: parent.width - 16
					height: width / aspect
					path: dialog.chooses ? dialog.editor.outputsPicture : ""
					colours: {
						const found = {}
						if (pointed !== "")
							found[pointed] = "#8fcf8f"
						for (const name of dialog.editor ? dialog.editor.outputs : [])
							found[name] = String(dialog.palette.highlight)
						return found
					}

					MouseArea {
						anchors.fill: parent
						hoverEnabled: true
						cursorShape: outputs.pointed !== "" ? Qt.PointingHandCursor : Qt.ArrowCursor
						onPositionChanged: mouse => outputs.pointed = dialog.backend.outputOfPart(outputs.areaAt(mouse.x, mouse.y))
						onExited: outputs.pointed = ""
						onClicked: mouse => dialog.editor.choose(dialog.backend.outputOfPart(outputs.areaAt(mouse.x, mouse.y)))
					}
				}
			}
			RowLayout {
				visible: dialog.chooses
				Label {
					Layout.fillWidth: true
					text: dialog.grabFailed ? qsTr("That key cannot be used. Try another one.")
						: qsTr("Click a button on the picture, or")
					wrapMode: Text.Wrap
				}
				Button {
					objectName: "grabButton"
					text: dialog.grabbing ? qsTr("Press a key…") : qsTr("Grab a key")
					icon.name: "input-keyboard"
					highlighted: dialog.grabbing
					onClicked: {
						dialog.grabFailed = false
						dialog.grabbing = true
						grabber.held = []
						grabber.forceActiveFocus()
					}
				}
				// Collects the keys that are down together, until one is let go
				Item {
					id: grabber
					objectName: "grabber"
					property var held: []
					onActiveFocusChanged: if (!activeFocus) dialog.grabbing = false
					Keys.onShortcutOverride: event => event.accepted = dialog.grabbing
					Keys.onPressed: event => {
						if (!dialog.grabbing)
							return
						event.accepted = true
						if (!event.isAutoRepeat && !held.includes(event.nativeScanCode))
							held = [...held, event.nativeScanCode]
					}
					Keys.onReleased: event => {
						if (!dialog.grabbing || event.isAutoRepeat)
							return
						event.accepted = true
						if (held.length === 0)
							return // the key that pressed the button
						dialog.grabFailed = !dialog.editor.grab(held)
						dialog.grabbing = false
					}
				}
			}
			Label {
				objectName: "laterHint"
				Layout.fillWidth: true
				visible: dialog.editor !== null && !dialog.editor.isButton
				text: qsTr("There is no visual editor for sticks, pads, triggers and the gyroscope yet. For now, edit the text of the action.")
				wrapMode: Text.Wrap
			}
			Label {
				visible: dialog.chooses
				Layout.fillWidth: true
				text: qsTr("Macros and modes can only be edited as text for now.")
				opacity: 0.7
				wrapMode: Text.Wrap
			}
			RowLayout {
				visible: dialog.editor !== null && !dialog.editor.isJson
				Label { text: qsTr("Name") }
				TextField {
					id: nameField
					objectName: "nameOfBinding"
					Layout.fillWidth: true
					placeholderText: qsTr("optional, such as Jump")
					Accessible.name: qsTr("Name")
					onTextChanged: if (!textArea.loading && dialog.editor) dialog.editor.setName(text)
				}
			}
			Label {
				id: caption
				text: dialog.editor && dialog.editor.isJson ? qsTr("Whole binding, as in the file") : qsTr("Action")
			}
			ScrollView {
				Layout.fillWidth: true
				Layout.preferredHeight: dialog.editor && (dialog.editor.isJson || !dialog.editor.isButton) ? 150 : 72
				TextArea {
					id: textArea
					objectName: "actionText"
					property bool loading: false
					textFormat: TextEdit.PlainText
					font.family: "monospace"
					wrapMode: TextEdit.Wrap
					placeholderText: qsTr("Nothing")
					Accessible.name: qsTr("Action")
					onTextChanged: if (!loading && dialog.editor) dialog.editor.setText(text)
				}
			}
			Label {
				objectName: "actionMeaning"
				Layout.fillWidth: true
				text: !dialog.editor ? "" : dialog.editor.error !== "" ? dialog.editor.error
					: qsTr("It will do: %1").arg(dialog.editor.words)
				textFormat: Text.PlainText
				color: dialog.editor && dialog.editor.error !== "" ? "#da4453" : caption.color // as every other text
				wrapMode: Text.Wrap
			}
			Label {
				objectName: "actionWarning"
				Layout.fillWidth: true
				visible: text !== ""
				text: dialog.editor ? dialog.editor.warning : ""
				textFormat: Text.PlainText
				wrapMode: Text.Wrap
			}
		}
	}

	footer: DialogButtonBox {
		Button {
			objectName: "clearButton"
			text: qsTr("Set to nothing")
			icon.name: "edit-clear"
			DialogButtonBox.buttonRole: DialogButtonBox.ResetRole
			onClicked: dialog.editor.clear()
		}
		Button {
			objectName: "okButton"
			text: qsTr("OK")
			icon.name: "dialog-ok-apply"
			enabled: dialog.editor !== null && dialog.editor.error === ""
			DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
			onClicked: dialog.apply()
		}
		Button {
			objectName: "cancelButton"
			text: qsTr("Cancel")
			icon.name: "dialog-cancel"
			DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
		}
	}
}
