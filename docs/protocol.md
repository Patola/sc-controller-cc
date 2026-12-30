SCCDaemon Protocol specification
--------------------------------

A program controls the running daemon through a unix socket. This document
describes the messages well enough to write a client without reading the
daemon's code.

## Connecting

The socket is `scc-cc/daemon.socket` in the user's configuration directory:
`$XDG_CONFIG_HOME` if that is set, `~/.config` otherwise. Only its owner can
open it. The file can be left over from a daemon that is no longer running, in
which case connecting fails.

To start the daemon, run `scc-cc-daemon start`; `stop` and `restart` work too.

Messages are UTF-8 text, one per line, ended by a newline. They are
case-sensitive. A message is either a name and a dot (`Unlock.`) or a name, a
colon and arguments (`Lock: A B`). Empty lines are ignored.

When a connection is accepted, the daemon describes its current state:

```
SCCDaemon
Version: 0.6.1.5
PID: 123456
Shared data: /usr/share/scc-cc
Controller: sc12345 sc 4 None
Controller Count: 1
Controller profile: sc12345 /home/user/.config/scc-cc/profiles/My Game.sccprofile
Current profile: /home/user/.config/scc-cc/profiles/My Game.sccprofile
Ready.
```

If something is wrong, `Error:` messages come in place of `Ready.`; the daemon
still accepts commands. The connection is held until one side closes it.

### Requests and replies

A client may send several commands without waiting. The daemon handles one
client's commands in order and answers each with one `OK.` or one `Fail: text`,
so the first reply belongs to the oldest unanswered command. Replies do not say
which command they are for.

**Exceptions:** `Restart.` is never answered, and `State.` is answered with
`State:` when it succeeds. Daemons up to v0.6.1.4 have
[a few more](#daemons-up-to-v0614).

Other messages, such as `Event:` or `Controller:`, can arrive at any time,
including between a command and its reply. A client should ignore messages it
does not know.

### Names of inputs

`Lock:`, `Observe:`, `Replace:` and `Event:` use these names:

| Name | Input | Values in `Event:` |
| --- | --- | --- |
| `STICK` | left stick | `x y` |
| `RSTICK` | right stick, on controllers that also have a right pad | `x y` |
| `LEFT` | left pad; the d-pad on controllers without a left pad | `x y` |
| `RIGHT` | right pad; the right stick on controllers without a right pad | `x y` |
| `CPAD` | touchpad in the centre (DS4, DS5) | `x y` |
| `DPAD` | d-pad, on controllers that also have a left pad | `x y` |
| `LT`, `RT` | triggers | `position previous_position` |
| any other button, below | | `1` pressed, `0` released |

Buttons: `A`, `B`, `X`, `Y`, `LB`, `RB`, `BACK`, `C`, `START`, `DOTS`, `LGRIP`,
`RGRIP`, `LGRIP2`, `RGRIP2`, `STICKPRESS`, `RSTICKPRESS`, `LPAD`, `RPAD`,
`CPADPRESS`, and the touch sensors `LPADTOUCH`, `RPADTOUCH`, `CPADTOUCH`,
`LSTICKTOUCH`, `RSTICKTOUCH`, `LGRIPTOUCH`, `RGRIPTOUCH`. `LPAD` and `RPAD` are
the pads being *pressed*; `LEFT` and `RIGHT` are the finger's position on them.
`LSTICK` is accepted as another name for `STICK`.

Positions go from -32768 to 32767, with 0 in the middle and up and right
positive. Triggers go from 0 to 255.

This includes `CPAD`: the top left corner of the touchpad is `-32768 32767` and
the bottom right one `32767 -32768`, although the touchpad is wider than high.
With the types `ds4evdev` and `ds5evdev`, positions near the right and bottom
edges can go past the end of the range, so a client should limit them.

Up to version 0.6.1.4, a DualSense over Bluetooth sent something else: `x` from
0 to 1919 from the left, and `y` from the top as the remainder of the position,
0 to 1079, divided by 256. Its type is `ds5`, the same as over USB.

When the finger is lifted from the touchpad, `CPADTOUCH 0` is sent and then
`CPAD 0 0`.

## Messages sent by daemon

#### `Controller: controller_id type flags config_file`
Describes one connected controller. Sent once for every controller, followed by
`Controller Count:`, to a new client and to every client when a controller is
connected or disconnected. The new list replaces the old one.

- `controller_id` identifies the controller, at least until the daemon exits.
  It contains no spaces.
- `type` names the driver, without spaces. The same controller can have
  different ones, depending on how it is connected; see the table below.
- `flags` is a decimal number, the sum of the values below that apply.
- `config_file` is the rest of the line: a JSON file that describes the
  controller for an interface, with its picture, button images and list of
  inputs. It is an absolute path, a file name in the `images` directory of the
  [shared data](#shared-data-path), or `None`.

| Type | Controller |
| --- | --- |
| `sc`, `scbt` | Steam Controller (2015); `scbt` over Bluetooth |
| `sc2` | Steam Controller 2 (2026) |
| `deck` | Steam Deck |
| `ds4`, `ds4bt_hidraw`, `ds4evdev` | DualShock 4 |
| `ds5`, `ds5bt_hidraw`, `ds5evdev` | DualSense |
| `hid`, `evdev` | any other controller |
| `rpad` | a gamepad on another device, over the network |
| `fake` | not a real controller, for testing |

Later versions may add types, so a client should show one it does not know as it
is.

| Flag | Meaning |
| --- | --- |
| 1 | Has a right stick. |
| 2 | The left stick and left pad (or d-pad) are reported separately. |
| 4 | The gyroscope reports angles, not a quaternion. Of no use to a client. |
| 8 | Has a touchpad in the centre (`CPAD`). |
| 16 | Has a d-pad. |
| 32 | Has no grips. |
| 64 | Is a Steam Deck. |
| 128 | Has a right pad as well as a right stick. |

With flag 1 but not 128, the right stick takes the place of the right pad and is
called `RIGHT`. With both, the stick is `RSTICK` and the pad is `RIGHT`. With
none of the flags the controller is laid out like the first Steam Controller.

#### `Controller Count: n`
Total number of connected controllers. Always follows the `Controller:`
messages, and is sent on its own when there are none.

#### `Controller profile: controller_id path`
The profile used by a controller. Sent to a new client, and to every client when
a profile is loaded. `path` is the full path of the file and may contain spaces.

#### `Current profile: path`
The same for the first controller. This one is sent even when no controller is
connected.

#### `Conflict: controller_id program`
Steam is reading this controller too, so both programs act on it. This is a
warning, not an error: the daemon goes on working and accepts commands as usual.
A client should tell the user, because it looks like a fault in the profile: the
touchpad moves the pointer and its click gives a mouse button, whatever they are
bound to, while other inputs work.

`program` is the rest of the line. It is `steam`, the only one the daemon looks
for; later versions may add others, and a client should not blame Steam for them.
The user can quit Steam, or start it in a way that makes it ignore the
controller. The README describes how, under
[Keep Steam away from PlayStation controllers](../README.md#keep-steam-away-from-playstation-controllers).
A client should not tell the user to turn off PlayStation Controller Support in
Steam's settings: Steam uses the controller all the same.

Sent for a DualShock 4 or DualSense over Bluetooth, which several programs can
read at once; never for one connected by USB. It is sent

- to a new client, once for every controller in conflict, after the
  `Controller:` and profile messages and before `Ready.` or `Error:`;
- to every client when a conflict starts. The daemon looks every 5 seconds, so
  this can be some seconds after Steam is started or the controller connected.

It is not repeated while the conflict lasts. Several controllers can be in
conflict at once, each with its own message.

```
Conflict: ds4 steam
No conflict: ds4
```

#### `No conflict: controller_id`
The conflict reported with `Conflict:` is over: Steam was closed or stopped
reading the controller, or the controller was disconnected. In the last case it
comes before the new list of controllers, otherwise within some seconds. Sent to
every client. Not sent for a controller without a conflict, nor to a new client.

A client that loses its connection should forget all conflicts, as the daemon
describes them again to a new connection. Daemons up to v0.6.1.4 send neither
message.

#### `Event: controller_id source values`
Input from a source that this client locked or observes. `source` and `values`
are described under [Names of inputs](#names-of-inputs).

```
Event: sc12345 A 1
Event: sc12345 LT 120 97
Event: sc12345 STICK -3000 14000
```

Small movements are left out: a position is sent when either axis has moved by
more than 300 since the last one sent (30 for `CPAD`), or when either is 0.

Locking or observing `LEFT`, `RIGHT`, `CPAD` or `DPAD` sends one event with
position `0 0` at once, before the reply. Loading a profile while they are
locked sends it again.

#### `Error: message`
Something is wrong, for example a device that cannot be opened. Sent to every
client, once for each problem. When all are solved, `Ready.` is sent.

#### `Ready.`
The daemon works as expected. Sent to a new client if there are no errors, and
to every client when the last error is solved.

#### `OK.`
The command succeeded.

#### `Fail: text`
The command failed. `text` is a short explanation on one line, in English.

#### `Reconfigured.`
Sent to every client, the sender included, after a `Reconfigure.` command.
Clients should read the configuration file again.

#### `State: ...`
Reply to `State.`

#### `Gesture: side gesturestring`
Result of a `Gesture:` command: the pad, and the moves made on it as the letters
`U`, `D`, `L` and `R`. There are none if the finger did not move far enough.

#### `SCCDaemon`
Identifies the daemon. Always the first line.

#### `Version: x.y.z`
Version of the daemon. Development versions have more parts.

#### `PID: xyz`
Process id of the daemon.

#### `Shared data: path`
The directory of the files installed with the program, as an absolute path that
may contain spaces. Sent once, to a new client, before the first `Controller:`
or `Controller Count:`. In it are, among others:

- `default_profiles`, the installed profiles;
- `images`, the pictures and the files that `Controller:` refers to.

It is `/usr/share/scc-cc` for most packages, but another directory for a daemon
started from a source folder or an AppImage. An AppImage uses a different one
each time it starts, so a client should not store the path.

Daemons up to v0.6.1.4 do not send this; see
[what to do then](#daemons-up-to-v0614).

## Commands sent from client

### Choosing a controller

#### `Controller: controller_id`
Commands apply to the first controller until this message chooses another one.
The choice holds for this connection.

Fails with `no such controller` if the id is not known.

#### `Controller.`
Goes back to the first controller.

### Profiles and configuration

#### `Profile: profile`
Loads a profile for the chosen controller. Everything after the colon is used,
without the spaces around it; there is no quoting. `profile` is one of:

- a name **without** `.sccprofile`, such as `Profile: Desktop`. The user's
  profiles are searched first, then the ones installed with the program;
- a full path inside one of those two directories, extension included. Any other
  path is refused with `Profile path outside allowed directories`.

The user's profiles are in `profiles`, next to the socket. The installed ones are
in `default_profiles` in the directory given by
[`Shared data:`](#shared-data-path). An installed profile with the same name as
one of the user's can only be chosen by its path.

`Controller profile:`, and `Current profile:` for the first controller, are sent
to every client before the reply.

If the file cannot be read, the command fails and the profile in use stays.
`OK.` does not mean that every action in it is valid: an action the daemon does
not understand is left out, and its input does nothing.

**Saving a profile in use.** The daemon reads the file only when it loads the
profile. It does not notice when the file is changed or deleted, and
`Reconfigure.` does not read it again. After saving:

- send `Profile:` again, even though the profile is the same;
- do so for every controller that uses it. The command loads it for the chosen
  controller only, and the others keep the old version. `Controller profile:`
  tells which ones use it;
- expect whatever the controller was holding down to be released. Locks,
  observations and replacements stay.

The daemon remembers the choice in the configuration file and loads that profile
when the controller connects again, reading the file anew. An installed profile
that was chosen by its path, because one of the user's has the same name, is
remembered as the installed one; daemons up to v0.6.1.4 load the user's instead.
A path that ends in `.mod` is not remembered.

**Trying out changes that are not saved.** Write them to a file beside the
profile, with `.mod` after the whole name, such as `My Game.sccprofile.mod`, and
load that by its full path; the name alone is not found. `Controller profile:`
then gives the `.mod` path, to every client. To go back, or after saving the
real file, load the profile itself, and delete the `.mod` file.

#### `Reconfigure.`
Reads the configuration file, `scc-cc/config.json` in the user's configuration
directory, and applies the settings of every controller. Send it after changing
the file. `Reconfigured.` follows the reply.

#### `Rescan.`
Looks for new devices. The reply is sent before the search starts.

#### `Restart.`
Restarts the daemon. There is no reply; the connection is closed.

### Using the controller

#### `Feedback: position amplitude`
Makes the controller vibrate or click. `position` is `LEFT`, `RIGHT` or `BOTH`,
`amplitude` a whole number from 0 to 32767.

#### `Led: brightness`
Sets the brightness of the controller's light, a whole number from 0 to 100.
Values outside the range are moved into it.

#### `Turnoff.`
Turns off the chosen controller, if it supports that.

#### `OSD: text`
Shows a message on the screen. Everything after the colon is text. `OK.` means
that the request was passed on to the program that draws it, not that the user
saw it. Fails if that program is not running.

### Reading and replacing inputs

These work on the chosen controller. They end when the client sends `Unlock.` or
disconnects, and stay in effect when another profile is loaded.

#### `Lock: source1 source2...`
Takes over inputs. What they are bound to stops working, and `Event:` messages
are sent to this client in its place.

Only one client can lock a source, and only once. If any source is taken, none
is locked and the command fails with `Cannot lock <source>`. An unknown name
fails with `Unknown source: <name>`.

#### `Observe: source1 source2...`
Sends `Event:` messages while the inputs go on working normally. Any number of
clients can observe the same source.

Fails with `Sniffing disabled.` unless `enable_sniffing` is `true` in the
configuration file. It is off by default, because it lets other programs see
the user's input. If any name is unknown, nothing is observed and the command
fails with `Unknown source: <name>`.

#### `Replace: source action`
Gives one source another action for the time being. The action is written as
described in [action-grammar.md](action-grammar.md), on one line.

Fails with `Cannot lock <source>` if the source is locked or already replaced,
and with `action rejected (blocked or parse error)` if the action cannot be read
or contains `shell`, `profile`, `restart`, `exit` or `turnoff`, which are not
allowed here.

#### `Unlock.`
Ends every lock, observation and replacement made by this client, on all
controllers. They cannot be ended one by one. Always succeeds.

#### `State.`
Asks for the state of the controller, as text on one line. It differs between
controllers and is meant for debugging. Needs `enable_sniffing`, like
`Observe:`. Fails with `no controller connected` if there is none.

#### `Gesture: side up_angle`
Asks for a gesture to be recognised on a pad: `LEFT`, `RIGHT` or `CPAD`.
`up_angle` is a whole number; it has no effect yet, so send 0.

The reply only says that the daemon is waiting. The pad does nothing else until
the user has drawn a gesture and lifted the finger. Then `Gesture:` is sent,
once.

## Messages for the daemon's own helpers

The daemon starts two programs, one that draws on the screen and one that
switches profiles by active window. They use the same socket. Other clients do
not need these messages, and should not send them.

#### `Register: osd`, `Register: autoswitch`
Sent by a helper to say what it is. A helper registered before under the same
name is disconnected.

#### `OSD: tool param1 param2...`
Sent *by the daemon* to the `osd` helper. `tool` is what to show, such as
`message`, `menu`, `gridmenu`, `radialmenu`, `dialog`, `keyboard`, `area`,
`gesture` or `clear`. Parameters are quoted as in a shell and are the arguments
of the `scc-cc-osd-*` command of that name, where there is one.

#### `Selected: menu_id item_id`
Sent by the `osd` helper when the user chooses a menu item. Arguments with
spaces or quotes are quoted as in a shell. Fails with
`Selected menu item is no longer valid` if there is no such item.

#### `Gestured: gesture_string`
Sent by the `osd` helper when the user has drawn a gesture.

## Daemons up to v0.6.1.4

They have these problems, which a client that may meet one has to avoid:

- `Led:` is not answered when it succeeds.
- `State.`, when `enable_sniffing` is on, closes the connection.
- `Observe:` closes the connection if a name is not known.
- `Gesture:` closes the connection.
- `Shared data:` is not sent, so a client cannot know where the installed
  profiles and pictures are. If `Ready.`, `Error:` or a `Controller` message
  arrives without it, choose profiles by name, which always works except for an
  installed profile with the same name as one of the user's. For that one, and
  for pictures, try `scc-cc` in the usual places, such as `/usr/local/share` and
  `/usr/share`. A wrong path in `Profile:` does no harm: the command fails and
  the profile in use stays.
