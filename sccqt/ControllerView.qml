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
	property string pointed: "" // the input under the pointer
	readonly property string pointedPart: {
		const all = [...look.left, ...look.right, ...look.centre, ...look.bottom, ...look.loose, ...look.others]
		for (const input of all) {
			if (input.key === pointed)
				return input.part
			if (input.press === pointed && pointed !== "")
				return pointed
		}
		return ""
	}

	contentWidth: Math.max(width, 760)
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
		onHoveredChanged: {
			if (hovered)
				view.pointed = key
			else if (view.pointed === key)
				view.pointed = ""
		}
	}

	component InputColumn: ColumnLayout {
		id: inputs
		property var model: []
		spacing: 4
		Repeater {
			model: inputs.model
			ColumnLayout {
				id: pair
				required property var modelData
				Layout.fillWidth: true
				spacing: 1
				AnInput {
					Layout.fillWidth: true
					input: pair.modelData
				}
				Loader {
					Layout.fillWidth: true
					active: pair.modelData.press !== ""
					visible: active
					sourceComponent: AnInput {
						input: pair.modelData
						isPress: true
					}
				}
			}
		}
	}

	ColumnLayout {
		id: column
		width: view.contentWidth
		height: view.contentHeight
		spacing: 10

		RowLayout {
			Layout.fillWidth: true
			Layout.fillHeight: true
			spacing: 10

			InputColumn {
				Layout.alignment: Qt.AlignTop
				Layout.preferredWidth: 205
				Layout.maximumWidth: 205
				model: view.look.left
			}
			ColumnLayout {
				spacing: 8

				Rectangle {
					Layout.fillWidth: true
					Layout.fillHeight: true
					Layout.minimumHeight: 200
					radius: 6
					color: "#ececec" // the pictures are made for a light background

					Picture {
						id: picture
						objectName: "controllerPicture"
						anchors.fill: parent
						anchors.margins: 8
						path: view.look.picture
						images: view.look.images
						colours: view.pointedPart === "" ? ({}) : ({ [view.pointedPart]: String(view.palette.highlight) })

						MouseArea {
							id: pointer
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
					}
					Label {
						objectName: "noPicture"
						anchors.centerIn: parent
						width: parent.width - 32
						visible: !picture.loaded
						text: qsTr("The picture of the controller was not found.")
						color: "#333333"
						horizontalAlignment: Text.AlignHCenter
						wrapMode: Text.Wrap
					}
				}
				Flow {
					Layout.fillWidth: true
					spacing: 8
					Repeater {
						model: view.look.centre
						InputColumn {
							required property var modelData
							width: 205
							model: [modelData]
						}
					}
				}
			}
			InputColumn {
				Layout.alignment: Qt.AlignTop
				Layout.preferredWidth: 205
				Layout.maximumWidth: 205
				model: view.look.right
			}
		}
		RowLayout {
			spacing: 8
			Repeater {
				model: view.look.bottom
				InputColumn {
					required property var modelData
					Layout.fillWidth: true
					Layout.preferredWidth: 1
					Layout.alignment: Qt.AlignTop
					model: [modelData]
				}
			}
		}
		Label {
			visible: others.visible
			text: qsTr("In this profile, but not on this controller:")
		}
		Flow {
			id: others
			Layout.fillWidth: true
			visible: view.look.others.length + view.look.loose.length > 0
			spacing: 8
			Repeater {
				model: [...view.look.loose, ...view.look.others]
				AnInput {
					required property var modelData
					input: modelData
					showsLabel: true
				}
			}
		}
	}
}
