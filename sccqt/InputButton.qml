// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls

// One input: its image, its name and what it does. A click opens its binding.
AbstractButton {
	id: button

	required property var backend
	required property var input // an entry of `backend.look`
	property bool isLine: false // one line, inside the button of its stick or pad
	property bool marked: false
	property color face: palette.button
	property real iconWidth: 52
	property real iconHeight: height - 10
	property real below: 0 // room for the lines inside it
	readonly property real textLeft: isLine ? 4 : iconWidth + 24
	readonly property string key: input.key
	readonly property var binding: backend.bindings[key] ?? { name: "", words: "", text: "", isSet: false }
	readonly property string words: binding.isSet ? binding.name || binding.words : qsTr("(not set)")

	objectName: "input " + key
	enabled: Boolean(backend.opened)
	implicitWidth: 200
	implicitHeight: isLine ? line.implicitHeight + 4 : 42
	hoverEnabled: true
	opacity: enabled || isLine ? 1 : 0.5
	Accessible.name: qsTr("%1: %2").arg(input.label).arg(words)
	onClicked: backend.edit(key)

	ToolTip.visible: hovered
	ToolTip.delay: 600
	ToolTip.text: binding.text === "" ? input.label : input.label + "\n" + binding.text

	background: Rectangle {
		radius: 4
		visible: !button.isLine || button.marked || button.visualFocus
		color: button.down ? button.palette.mid : button.isLine ? "transparent" : button.face
		border.width: button.marked || button.visualFocus ? 2 : 1
		border.color: button.marked || button.visualFocus ? button.palette.highlight : button.palette.mid
	}

	contentItem: Item {
		Image {
			visible: !button.isLine
			x: 10
			anchors.verticalCenter: parent.verticalCenter
			width: button.iconWidth
			height: button.iconHeight
			source: button.isLine ? "" : button.input.icon
			sourceSize: Qt.size(width * 2, height * 2)
			fillMode: Image.PreserveAspectFit
			smooth: true
		}
		Column {
			x: button.textLeft
			y: (parent.height - button.below - height) / 2
			width: parent.width - x - 6
			Label {
				id: line
				objectName: "does " + button.key
				width: parent.width
				text: button.isLine ? qsTr("%1: %2").arg(button.input.does).arg(button.words) : button.words
				textFormat: Text.PlainText
				color: button.palette.buttonText
				font.pointSize: Qt.application.font.pointSize * (button.isLine ? 0.85 : 1)
				opacity: button.binding.isSet ? 1 : 0.7
				elide: Text.ElideRight
				wrapMode: Text.Wrap
				maximumLineCount: button.isLine ? 2 : other.visible || button.height < 50 ? 1 : button.height < 90 ? 2 : 3
			}
			Label {
				id: other
				width: parent.width
				visible: !button.isLine && button.height > 38 && button.binding.name !== "" && button.binding.words !== button.binding.name
				text: button.binding.words
				textFormat: Text.PlainText
				color: button.palette.buttonText
				font.pointSize: Qt.application.font.pointSize * 0.85
				opacity: 0.75
				elide: Text.ElideRight
			}
		}
	}
	padding: 0
}
