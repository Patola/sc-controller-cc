Controller description files
----------------------------

A description file tells an interface how to show one kind of controller: which
picture, which button images, and which inputs the controller has. The daemon
names the file in the last part of its [`Controller:`
message](protocol.md#controller-controller_id-type-flags-config_file).

It is JSON. An interface reads it and must not write to it.

## Where it is

- **A file name**, such as `sc2.config.json`: in the `images` directory of the
  [shared data](protocol.md#shared-data-path).
- **An absolute path**: a file made when the user registered an unknown
  controller. It is in `devices`, next to the daemon's socket. The daemon reads
  the same file to decode the controller, so it has more in it; see
  [Files of registered controllers](#files-of-registered-controllers).
- **`None`**: there is no file. Use the defaults below, as for an empty file.

If the file is missing or damaged, use the defaults too.

| File | Controller types |
| --- | --- |
| `sc-config.json` | first Steam Controller: `sc`, `scbt` |
| `sc2.config.json` | Steam Controller of 2026: `sc2` |
| `deck.config.json` | Steam Deck: `deck` |
| `ds4-config.json` | DualShock 4 |
| `ds5-config.json` | DualSense |
| `remotepad.json` | gamepad on a phone, over the network: `rpad` |
| `x360-config.json` | none by itself; the user can choose it for any controller |

## Contents

Every key is optional. Ignore keys that are not described here; those that start
with `_` are comments.

### `gui`

| Key | Meaning | Default |
| --- | --- | --- |
| `background` | name of the picture, without `.svg` | `sc` |
| `buttons` | names of the button images, by position | those of the group `sc`, see below |
| `no_buttons_in_gui` | `true` if the picture already shows its buttons and none may be drawn on it | `false` |

The position in `buttons` says which button an image is for, counting from 0:

| 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
| - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - | - |
| `A` | `B` | `X` | `Y` | `BACK` | `C` | `START` | `LB` | `RB` | `LT` | `RT` | `STICK` | `LPAD` | `RPAD` | `RGRIP` | `LGRIP` | `DOTS` |

So on a DualShock 4, position 0 has `CROSS`, the image to show for `A`.

Only positions 0 to 6 and 16 are drawn on the picture; how is described in
[controller-pictures.md](controller-pictures.md#button-images). The list can be
shorter, and it can name an image that does not exist (`LG` and `RG` do not).
Show no image then.

### `buttons`

The buttons that the controller has. It is a list of names, or, in files that the
daemon also uses to decode a controller, an object whose *values* are the names.
The keys of the object are of no use to an interface.

Most names are those in [protocol.md](protocol.md#names-of-inputs). Three are
different: `LPADPRESS` means `LPAD`, `RPADPRESS` means `RPAD` and `LSTICKPRESS`
means `STICKPRESS`. `CPAD` in this list means that there is a touchpad in the
centre.

**The list is not complete.** The one for the DualShock 4, for example, leaves
out the triggers and the stick presses. Only these are listed wherever they
exist, so only these may be hidden when they are missing: `LGRIP2`, `RGRIP2`,
`LGRIPTOUCH`, `RGRIPTOUCH`, `LSTICKTOUCH`, `RSTICKTOUCH`. For the grips, use the
flag "Has no grips" of the `Controller:` message.

If the key is missing: `A`, `B`, `X`, `Y`, `BACK`, `C`, `START`, `LB`, `RB`, `LT`,
`RT`, `STICKPRESS`, `LPAD`, `RPAD`, `LGRIP`, `RGRIP`.

### `axes`

The sticks, pads and triggers that the controller has. It is a list of names, or
an object whose values are either names or objects with the name in `axis`.

| Name | Input |
| --- | --- |
| `stick_x`, `stick_y` | left stick |
| `rstick_x`, `rstick_y` | right stick, on controllers that also have a right pad |
| `lpad_x`, `lpad_y` | left pad, or the d-pad |
| `rpad_x`, `rpad_y` | right pad, or the right stick |
| `dpad_x`, `dpad_y` | d-pad, on controllers that also have a left pad |
| `ltrig`, `rtrig` | triggers |

An input exists if either of its two names is listed. Some files have only one of
them, by mistake.

If the key is missing: left stick, `lpad`, `rpad` and both triggers.

### `gyros`

`true` if the controller has a gyroscope that can be used. If the key is missing,
it is `true` when `background` is `sc`, and `false` otherwise.

## Images beside the picture

An interface that lists the inputs beside the picture can show an image for each.
Take the first that exists:

1. `images/<background>/<INPUT>.svg`, such as `images/sc2/LGRIP.svg`. These are
   made for one controller. `sc`, `sc2` and `deck` have some.
2. `images/button-images/<INPUT>.bw.svg`
3. `images/button-images/<INPUT>.svg`

## Names of the paddles

The Steam Controller of 2026 and the Steam Deck print the same names on
their paddles, but the daemon numbers them the other way round:

| Input | `sc2` | `deck` |
| --- | --- | --- |
| `LGRIP`, `RGRIP` | L4, R4 (upper) | L5, R5 (lower) |
| `LGRIP2`, `RGRIP2` | L5, R5 (lower) | L4, R4 (upper) |

## Groups of button images

`images/button-images/groups.json` is a list of sets of button images that the
user can choose from when registering a controller. Each has a `key`, a `type`,
which is always `buttons`, and `buttons`, in the order of `gui.buttons` for the
first eleven positions. The keys are `sc`, `xo` (PlayStation), `1234` and `snes`.

## Files of registered controllers

Besides the above, they contain what the daemon needs. An interface that only
shows the controller can ignore it.

- The keys of `buttons` and `axes` are the numbers that the device gives to its
  buttons and axes.
- The objects in `axes` also have `min`, `max` and, except for triggers,
  `deadzone`. If `min` is greater than `max`, the axis is inverted.
- `dpads` is for d-pads that the device reports as buttons. Each value is as in
  `axes`, with `positive`, which is `true` if the button stands for the positive
  direction, and `button`, the name of the button.

The file name is `hid-` or `evdev-`, the name of the device and `.json`. For
`hid`, the name starts with the USB numbers, such as `054c:09cc-`. Deleting the
file unregisters the controller, after the daemon restarts.
