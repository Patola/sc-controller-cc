// SPDX-FileCopyrightText: 2026 Cláudio Sampaio
// SPDX-License-Identifier: MIT
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import sccqt

// The picture of the controller, with what each input does around it.
ScrollView {
	id: view

	required property var backend
	readonly property var look: backend.look
	readonly property real sideWidth: Math.max(190, Math.min(372, contentWidth * 0.25))
	// The images are black lines, which need something lighter than most dark themes
	readonly property bool isDark: palette.button.hslLightness < 0.3
	readonly property color face: isDark ? Qt.lighter(palette.button, 1.45) : palette.button
	property string pointed: "" // the input under the pointer
	readonly property color usedColour: "#3cb860"
	readonly property color ballColour: "#1f5fe0" // blue as in the GTK interface
	// The part of the picture that belongs to each input
	readonly property var parts: {
		const found = {}
		for (const place of ["leftTop", "leftBottom", "rightTop", "rightBottom", "centre", "bottom"]) {
			for (const input of look[place]) {
				for (const one of [input, ...input.inside])
					found[one.key] = one.part
			}
		}
		return found
	}
	readonly property var colours: {
		const found = {}
		if (parts[pointed])
			found[parts[pointed]] = String(palette.highlight)
		for (const key of backend.pressed) {
			if (parts[key])
				found[parts[key]] = String(usedColour)
		}
		return found
	}
	contentWidth: Math.max(width, 860)
	padding: 0

	// Setting the height arranges the column again, which can change its own
	// height, so this must not happen while the value is being worked out
	Binding {
		target: view
		property: "contentHeight"
		value: Math.max(view.height, column.implicitHeight)
		delayed: true
	}

	// Not called "Input": PySide has a type of that name, and aborts when it takes this for it
	component AnInput: InputButton {
		backend: view.backend
		marked: view.pointed === key
		// Pressed fills it. Touched or moved only puts a line around it
		readonly property bool isTouched: view.backend.touched.includes(key)
		face: view.backend.pressed.includes(key) ? Qt.tint(view.face, Qt.alpha(view.usedColour, 0.55)) : view.face
		frame: isTouched ? view.usedColour : marked || visualFocus ? palette.highlight : "transparent"
		onHoveredChanged: {
			if (hovered)
				view.pointed = key
			else if (view.pointed === key)
				view.pointed = ""
		}
	}

	readonly property var weights: ({ pad_left: 1.15, pad_right: 1.15, LGRIPTOUCH: 0.85, RGRIPTOUCH: 0.85 })

	// A stick or pad, with what pushing it in and touching it do at the bottom
	component LargeInput: Item {
		id: large
		required property var modelData
		property alias iconWidth: main.iconWidth
		property alias iconHeight: main.iconHeight
		AnInput {
			id: main
			anchors.fill: parent
			input: large.modelData
			below: lines.height
		}
		Column {
			id: lines
			anchors.right: parent.right
			anchors.bottom: parent.bottom
			anchors.margins: 4
			width: parent.width - main.textLeft
			Repeater {
				model: large.modelData.inside
				AnInput {
					required property var modelData
					width: lines.width
					input: modelData
					isLine: true
				}
			}
		}
	}

	readonly property var heights: ({ dpad: 108, C: 55, BACK: 34, START: 34, A: 34, B: 34, X: 34, Y: 34 })
	readonly property var iconWidths: ({ dpad: 92, C: 44, BACK: 42, START: 42, A: 24, B: 24, X: 24, Y: 24 })

	component SideInput: AnInput {
		required property var modelData
		input: modelData
		iconWidth: view.iconWidths[key] ?? 52
		Layout.fillWidth: true
		Layout.preferredHeight: view.heights[key] ?? 42
		// A little more room around the large one
		Layout.topMargin: key === "dpad" ? 6 : 0
		Layout.bottomMargin: key === "dpad" ? 6 : 0
	}

	component Side: ColumnLayout {
		id: side
		property var upper: []
		property var lower: []

		Layout.fillHeight: true
		Layout.preferredWidth: view.sideWidth
		Layout.maximumWidth: view.sideWidth
		spacing: 6
		Repeater {
			model: side.upper
			SideInput {}
		}
		Item {
			Layout.fillHeight: true
			Layout.minimumHeight: 6
		}
		Repeater {
			model: side.lower
			SideInput {}
		}
	}

	ColumnLayout {
		id: column
		width: view.contentWidth
		height: view.contentHeight
		spacing: 12

		RowLayout {
			Layout.fillWidth: true
			Layout.fillHeight: true
			spacing: 12

			Side {
				upper: view.look.leftTop
				lower: view.look.leftBottom
			}
			ColumnLayout {
				spacing: 8

				Picture {
					id: picture
					objectName: "controllerPicture"
					Layout.fillWidth: true
					Layout.fillHeight: true
					Layout.minimumHeight: 200
					path: view.look.picture
					images: view.look.images
					face: view.isDark ? String(view.face) : ""
					colours: view.colours

					MouseArea {
						anchors.fill: parent
						hoverEnabled: true
						cursorShape: view.backend.opened && inputAt(mouseX, mouseY) !== "" ? Qt.PointingHandCursor : Qt.ArrowCursor

						function inputAt(x, y) {
							return view.backend.inputOfPart(picture.areaAt(x, y))
						}
						onPositionChanged: mouse => view.pointed = inputAt(mouse.x, mouse.y)
						onExited: view.pointed = ""
						onClicked: mouse => view.backend.edit(inputAt(mouse.x, mouse.y))
					}
					// Where the sticks and pads are touched or moved to
					Repeater {
						model: ["stick", "rstick", "pad_left", "pad_right", "cpad", "dpad"]
						Rectangle {
							required property string modelData
							readonly property var position: view.backend.dots[modelData] ?? []
							readonly property point centre: {
								picture.width; picture.height; picture.loaded; picture.path // when to look again
								return picture.pointOf(modelData, position, width / 2)
							}
							objectName: "dot " + modelData
							visible: position.length === 2 && centre.x > -1000
							x: centre.x - width / 2
							y: centre.y - height / 2
							width: Math.max(10, Math.min(picture.width / picture.aspect, picture.height) * 0.05)
							height: width
							radius: width / 2
							color: view.ballColour
							border.width: 2
							border.color: "white" // to be seen on a control that is pressed as well
						}
					}
					Label {
						objectName: "noPicture"
						anchors.centerIn: parent
						width: parent.width - 32
						visible: !picture.loaded
						text: qsTr("The picture of the controller was not found.")
						horizontalAlignment: Text.AlignHCenter
						wrapMode: Text.Wrap
					}
				}
				CheckBox {
					objectName: "showInput"
					Layout.alignment: Qt.AlignHCenter
					visible: view.backend.current !== null
					text: qsTr("Show Input")
					checked: view.backend.sniffing
					onToggled: {
						view.backend.setSniffing(checked)
						checked = Qt.binding(() => view.backend.sniffing)
					}
					ToolTip.visible: hovered
					ToolTip.delay: 600
					ToolTip.text: qsTr("Shows what you press, touch and move on the controller.\nWhile this is on, other programs that you run can see it too,\nalso after this window is closed.")
				}
				RowLayout {
					Layout.alignment: Qt.AlignHCenter
					Layout.fillWidth: false
					spacing: 8
					Repeater {
						model: view.look.centre
						LargeInput {
							Layout.preferredWidth: 220
							Layout.preferredHeight: 73
							iconWidth: 62
						}
					}
				}
			}
			Side {
				upper: view.look.rightTop
				lower: view.look.rightBottom
			}
		}
		RowLayout {
			spacing: 12
			Repeater {
				model: view.look.bottom
				LargeInput {
					Layout.fillWidth: true
					Layout.preferredWidth: 200 * (view.weights[modelData.key] ?? 1)
					Layout.preferredHeight: 127
					iconWidth: Math.min(104, width * 0.42)
				}
			}
		}
	}
}
