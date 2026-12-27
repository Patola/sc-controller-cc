// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// One input: its image, its name and what it does. A click opens its binding.
AbstractButton {
	id: button

	required property var backend
	required property var input // an entry of `backend.look`
	property bool isPress: false // for pushing in the stick or pad above it
	property bool showsLabel: false // for inputs that are not where one expects them
	property bool marked: false
	readonly property string key: isPress ? input.press : input.key
	readonly property string label: isPress ? input.pressLabel : input.label
	readonly property var binding: backend.bindings[key] ?? { name: "", words: "", text: "", isSet: false }

	objectName: "input " + key
	enabled: Boolean(backend.opened)
	padding: 5
	implicitWidth: 205
	implicitHeight: Math.max(isPress ? 26 : 42, contentItem.implicitHeight + 2 * padding)
	hoverEnabled: true
	opacity: enabled ? 1 : 0.5
	Accessible.name: qsTr("%1: %2").arg(label).arg(binding.name || binding.words)
	onClicked: backend.edit(key)

	ToolTip.visible: hovered
	ToolTip.delay: 600
	ToolTip.text: binding.text === "" ? label : label + "\n" + binding.text

	background: Rectangle {
		radius: 4
		color: button.down ? button.palette.mid : button.palette.button
		border.width: button.marked || button.visualFocus ? 2 : 1
		border.color: button.marked || button.visualFocus ? button.palette.highlight : button.palette.mid
	}

	contentItem: RowLayout {
		spacing: 8

		// The images are dark lines, so they need a light background
		Rectangle {
			visible: !button.isPress && button.input.icon !== ""
			Layout.preferredWidth: 42
			Layout.preferredHeight: 32
			radius: 3
			color: "#ececec"
			Image {
				anchors.fill: parent
				anchors.margins: 2
				source: button.input.icon === "" ? "" : "file://" + encodeURI(button.input.icon).replace(/#/g, "%23").replace(/\?/g, "%3F")
				sourceSize: Qt.size(76, 56)
				fillMode: Image.PreserveAspectFit
				smooth: true
			}
		}
		ColumnLayout {
			spacing: 0
			Label {
				Layout.fillWidth: true
				visible: button.showsLabel || (!button.isPress && button.input.icon === "")
				text: button.label
				textFormat: Text.PlainText
				color: button.palette.buttonText
				font.pointSize: Qt.application.font.pointSize * 0.85
				opacity: 0.75
				elide: Text.ElideRight
			}
			Label {
				objectName: "does " + button.key
				Layout.fillWidth: true
				text: (button.isPress ? qsTr("Pressed: %1") : "%1").arg(button.binding.name || button.binding.words)
				textFormat: Text.PlainText
				color: button.palette.buttonText
				font.bold: button.binding.name !== ""
				font.pointSize: Qt.application.font.pointSize * (button.isPress ? 0.9 : 1)
				opacity: button.binding.isSet ? 1 : 0.55
				elide: Text.ElideRight
				maximumLineCount: 1
			}
			Label {
				Layout.fillWidth: true
				visible: !button.isPress && button.binding.name !== "" && button.binding.words !== button.binding.name
				text: button.binding.words
				textFormat: Text.PlainText
				color: button.palette.buttonText
				font.pointSize: Qt.application.font.pointSize * 0.85
				opacity: 0.75
				elide: Text.ElideRight
				maximumLineCount: 1
			}
		}
	}
}
