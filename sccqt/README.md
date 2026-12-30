# sccqt

A new interface for SC Controller, written with Qt6 and QML
([#28](https://github.com/Patola/sc-controller-cc/issues/28)). It is a separate
program: it talks to the daemon over its socket and handles profile files with
[`sccprofile`](../sccprofile). The GTK interface is still the one to use.

So far it shows a picture of the connected controller with what each input does
in the current profile, and edits those bindings. Sticks, pads, triggers, the gyro,
macros and modes can only be edited as text. The settings page of a controller is
empty.

## Running it

It needs Python 3.11 or later and PySide6. From the top folder of the repository:

```bash
python3 -m sccqt
```

Where the package is installed, the command is `sccqt`. With pip, the `qt` extra
installs PySide6 too: `pip install "sccontroller-cc[qt]"`.

It does not start the daemon. It connects when there is one, and again when the
connection is lost.

If the daemon reports that Steam is acting on a controller too, a message above the
picture says so until that ends or the message is dismissed.

## Editing

The window is arranged like the GTK one, and can be resized. Choose the profile at
the top, and the controller if there are several, then click an input, on the
picture or on its button beside it. What a profile binds that the controller does
not have is not shown, and stays as it is.

- For a button, click a gamepad or mouse button on the picture in the dialog, or
  use "Grab a key" and press a key, alone or with others.
- For every input, the text of the action can be changed. A mistake is explained
  and must be corrected before OK. A binding with more than an action, such as
  modes, is shown as the JSON in the profile.
- OK puts the change into effect on the controller at once. It is not in the
  profile file until it is saved. Undo and redo go through the changes since the
  profile was opened.
- A binding that is only looked at stays exactly as it was, character by
  character.

To try out changes, the program writes a copy with `.mod` added to the name of the
profile and has the daemon use that, as [the protocol](../docs/protocol.md)
describes. After a save, or when the changes are dropped, the controller goes back
to the profile itself and the copy is deleted. If another program left such a copy
with other contents, it is first renamed to end in `.mod.old`.

## Showing what is pressed

With "Show Input" under the picture, a button, trigger, stick or pad lights up
while it is pressed. A blue ball shows where a stick, pad or d-pad is touched or moved
to. The gyro is not shown.

This needs `enable_sniffing` in [the configuration](../docs/config-file.md), which
lets every program of the user see what is done on the controller. The checkbox
turns that setting on and off, and its tooltip says so.

Only the controller that is shown is observed, and only while its picture is.

## Saving

- A profile is replaced in one step, so a save that fails leaves the old file.
- Profiles that came with the program are never written. "Save as" makes a copy
  among your own profiles.
- If another program changed the file since it was opened, it is not saved over.
- The layout of the file may change the first time it is saved. Its meaning does
  not.

## The files

| File | Contents |
| --- | --- |
| `client.py` | The connection to the daemon |
| `profiles.py` | Finding, opening and saving profiles, without Qt |
| `looks.py` | Which picture, inputs and button images a controller has, without Qt |
| `picture.py` | Drawing a picture with its button images, and finding what is at a point |
| `words.py` | Actions in readable words, without Qt |
| `editing.py` | Reading, changing and undoing bindings, without Qt |
| `live.py` | What is pressed, touched and moved, from the daemon's events, without Qt |
| `config.py` | Reading and changing the configuration file, without Qt |
| `backend.py` | What the window shows and what its buttons do |
| `*.qml` | The window |

The pictures come from the daemon's `Shared data:` folder. In `ds4.svg` and
`ds5.svg` the areas of the Share and Options buttons are beside the buttons as
drawn, so `picture.py` has its own places for those. The pictures are partly
transparent and made for a light window. In a dark theme they get something lighter
behind them, only where the controller is.

The tests are `tests/test_sccqt_*.py`. They use a stand-in daemon on a temporary
socket, never the real one. Those that need PySide6 are skipped without it.

## Licence and contributing

This directory is under the [MIT licence](LICENSE). The rest of the repository
is GPL-2.0-only, except `sccprofile/`.

To keep that separation, the program is written without reference to the GPL
code. **Do not read or copy from `scc_cc/` when changing it**, and never import
it. Work from [the daemon's protocol](../docs/protocol.md), the format documents
in [docs](../docs) and [the notes for this interface](../docs/qt-interface-notes.md),
and ask when something is not specified. Say in each commit message that it was
written without reference to `scc_cc`.
