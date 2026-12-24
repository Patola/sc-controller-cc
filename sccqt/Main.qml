// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
	id: window

	required property var backend

	width: 640
	height: 680
	minimumWidth: 420
	minimumHeight: 360
	visible: true

	StackView {
		id: stack
		objectName: "stack"
		anchors.fill: parent
		initialItem: HomePage {
			backend: window.backend
			onSettingsRequested: controller => stack.push(settingsPage, { controller: controller })
		}
	}

	Component {
		id: settingsPage
		SettingsPage {
			onClosed: stack.pop()
		}
	}

	// The settings of a controller that is gone cannot be changed
	Connections {
		target: window.backend
		function onControllersChanged() {
			const page = stack.currentItem
			if (page instanceof SettingsPage && !window.backend.controllers.includes(page.controller))
				stack.pop(null, StackView.Immediate)
		}
	}

	footer: ToolBar {
		visible: window.backend.notice !== ""
		RowLayout {
			anchors.fill: parent
			anchors.leftMargin: 12
			Label {
				objectName: "notice"
				Layout.fillWidth: true
				text: window.backend.notice
				textFormat: Text.PlainText
				wrapMode: Text.Wrap
			}
			ToolButton {
				text: qsTr("Dismiss")
				onClicked: window.backend.dismissNotice()
			}
		}
	}
}
