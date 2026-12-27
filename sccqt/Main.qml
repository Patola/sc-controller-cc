// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
	id: window

	required property var backend

	property bool ready: false // to close

	width: 1060
	height: 800
	minimumWidth: 480
	minimumHeight: 400
	visible: true

	StackView {
		id: stack
		objectName: "stack"
		anchors.fill: parent
		initialItem: EditorPage {
			id: editorPage
			backend: window.backend
			onSettingsRequested: controller => stack.push(settingsPage, { controller: controller })
		}
	}

	// A controller must not be left with changes that are not in any file
	onClosing: close => {
		if (ready)
			return
		close.accepted = false
		stack.pop(null, StackView.Immediate)
		editorPage.guard(() => window.backend.leave())
	}
	Connections {
		target: window.backend
		function onLeft() {
			window.ready = true
			Qt.callLater(window.close) // it does nothing while a close is being handled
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
