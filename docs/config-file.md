Configuration file
------------------

The daemon, the interfaces and the on-screen display share one configuration
file: `config.json`, next to the daemon's socket (see
[protocol.md](protocol.md#connecting)). It is JSON.

## Reading and writing it

**More than one program writes to this file.** The daemon does when a profile is
chosen, and the on-screen display when it updates the recent profiles. An
interface that keeps a copy in memory and writes all of it back undoes their
changes. So:

1. Read the file again just before writing it.
2. Change only the keys that the user changed. Keep everything else, including
   keys that are not described here.
3. Write to a temporary file in the same directory, then rename it over the
   original. If the file is damaged, the daemon puts it aside as
   `config.json.broken.1` (or the next free number) and starts with default
   settings, so the user seems to lose everything.
4. Send [`Reconfigure.`](protocol.md#reconfigure) to the daemon.

Wait until the user has stopped moving a slider before saving; the GTK interface
waits one second.

When `Reconfigured.` arrives, another program has changed the file: read it
again. The changes that the daemon and the on-screen display make by themselves
are not announced.

Any key can be missing. Use the default then, and do not treat it as an error. If
the file does not exist, the daemon creates it.

## When a change takes effect

| Setting | Takes effect |
| --- | --- |
| `controllers`, `autoswitch`, `osd_colors`, `osk_colors`, `osd_style` | after `Reconfigure.` |
| `enable_sniffing` | at once |
| `ignore_serials` | when a controller connects |
| `drivers`, `output`, `fix_xinput` | after the daemon restarts |

Tell the user when a restart is needed, and offer to do it with `Restart.` It
interrupts every controller, so do not do it without asking.

## Settings of a controller

`controllers` is an object with one entry for each controller, under the id from
its `Controller:` message. A controller that has never been configured has none;
create it with the defaults.

| Key | Meaning | Values | Default |
| --- | --- | --- | --- |
| `name` | name shown to the user | text | the id |
| `icon` | file name of its icon | see below | `null` |
| `led_level` | brightness of the light | 0 to 100 | 80 |
| `idle_timeout` | turn off after this many seconds without input | 1 to 32767 | 600 |
| `input_rotation_l` | rotation of the left pad, in degrees | -180 to 180 | 20 |
| `input_rotation_r` | rotation of the right pad, in degrees | -180 to 180 | -20 |
| `menu_control` | what moves the selection in menus | `STICK`, `LEFT`, `RIGHT` | `STICK` |
| `menu_confirm` | button that confirms | name of a button | `A` |
| `menu_cancel` | button that cancels | name of a button | `B` |
| `profile` | name of the profile to load when it connects | text or `null` | `null` |
| `profile_installed` | whether that is the installed profile, although the user has one with the same name | `true`, `false` | `false` |
| `osd_alignment` | nothing uses it | 0, 1 | 0 |

- If an existing entry lacks `input_rotation_l` or `input_rotation_r`, the value
  is 0 and not the default above.
- `menu_control` can be `LSTICK` in a file from another version of the program.
  It means `STICK`.
- The daemon writes `profile` and `profile_installed` when it receives
  `Profile:`. An interface should send that and leave the keys alone.
- With `profile` set to `null`, the controller gets the first of
  `recent_profiles`.

### Which controllers use them

The daemon passes these settings on only to some types of controller. Do not
offer the others; see [qt-interface-notes.md](qt-interface-notes.md).

| Setting | Controller types |
| --- | --- |
| `led_level` | `sc`, `scbt`, `sc2`, `ds5` |
| `idle_timeout` | `sc` |
| `input_rotation_l`, `input_rotation_r` | `sc`, `scbt` |

On a DualSense (`ds5`), `Led:` does nothing. Its light only changes when the file is saved and `Reconfigure.` is sent. The colour of the
light comes from the number at the end of the icon's name: 0 green, 1 blue, 2 red,
3 yellow, 4 cyan, 5 orange, 6 magenta. Without an icon it is blue.

### Icons

Icons are in `controller-icons` next to the daemon's socket, for those the user
adds, and in `images/controller-icons` in the shared data. The first is searched
first. The installed ones are called `<type>-<number>.svg`, with 0 to 6 for
different colours, so `ds4-2.svg` is for a controller of type `ds4`. `deck` has
only number 0.

When `icon` is `null`, the interface chooses one and saves it: the first that
starts with the type of the controller and that no other controller has. If there
is none, any will do.

## Other settings

| Key | Meaning | Default |
| --- | --- | --- |
| `enable_sniffing` | allows `Observe:` and `State.` in the [protocol](protocol.md), so that an interface can show what is pressed. Other programs can then see the user's input as well, so say that where it is turned on. | `false` |
| `ignore_serials` | `true` gives controllers an id by the order in which they connect. `false` uses the serial number of a Steam Controller, so that it always gets its own settings. The option is best shown to the user the other way round, as "use serial numbers". | `true` |
| `recent_profiles` | names of the profiles used last, the newest first | three installed ones |
| `recent_max` | length of that list | 10 |
| `autoswitch_osd` | shows a message when a profile is switched automatically | `true` |
| `fix_xinput` | stops the emulated gamepad from moving the pointer in X11 | `true` |
| `windows_opacity` | nothing uses it | 0.95 |

### `drivers`

An object with `true` or `false` for each driver. A driver that is missing from
the file and from this list is off.

| Name | Controllers | Default |
| --- | --- | --- |
| `sc_dongle` | first Steam Controller, wireless | `true` |
| `sc_by_cable` | first Steam Controller, by cable | `true` |
| `sc_by_bt` | first Steam Controller, Bluetooth | `true` |
| `sc2` | Steam Controller of 2026 | `true` |
| `steamdeck` | Steam Deck | `true` |
| `ds4drv` | DualShock 4. Needs `hiddrv` or `evdevdrv`. | `true` |
| `ds5drv` | DualSense | `true` |
| `hiddrv` | registered controllers, through USB | `true` |
| `evdevdrv` | registered controllers, through the kernel | `true` |
| `fake` | simulated controllers, for development. Do not show it. | `false` |

### `output`

The gamepad that games see.

| Key | Meaning | Default |
| --- | --- | --- |
| `enabled` | `false` creates no gamepad; keyboard and mouse still work | `true` |
| `rumble` | passes rumble on to the controller. Has no effect without a gamepad. | `true` |
| `name`, `vendor`, `product`, `version` | how it presents itself; the last three are hexadecimal, as text | an Xbox 360 controller |
| `buttons`, `axes` | number of buttons, and the range of each axis | |

An interface should only offer the first two. Games may stop recognising the
gamepad if the others change.

### `autoswitch`

A list of rules that change the profile by the active window. The daemon runs the
program that does it only while the list is not empty. It works with X11 windows,
which includes those shown through XWayland, and looks once a second.

```json
{
	"condition": { "title": "Firefox", "wm_class": "firefox" },
	"action": "profile('Desktop')"
}
```

`condition` has one or more of these, and all of them have to match:

| Key | Matches when |
| --- | --- |
| `title` | the title contains this text |
| `exact_title` | the title is this text |
| `regexp` | the title matches this Python regular expression, from its beginning |
| `wm_class` | this is one of the two parts of the window's class |

A condition without any of them never matches. In v0.6.1.4, one with only
`exact_title` never matches either.

`action` is written as in [actions.md](actions.md). `profile('Name')`, `turnoff()`
and `restart()` work. If several rules match, all of their actions run.

### Appearance of the on-screen display

- `osd_style` is the name of a file in `osd-styles` in the shared data, one that
  ends in `.gtkstyle.css`.
- `osd_colors`, `osk_colors` (the on-screen keyboard) and `gesture_colors` are
  objects with colours. The first two use six hexadecimal digits, red, green and
  blue. The last uses eight, with the opacity at the end. None has a `#`.
- `osd_color_theme` is the name of the preset last chosen, or `null` once the user
  has changed a colour. Presets are the files in `osd-styles` that end in
  `.colors.json`. To apply one, copy its `osd_colors` and `osk_colors`.

| Group | Keys |
| --- | --- |
| `osd_colors` | `background`, `border`, `text`, `menuitem_border`, `menuitem_hilight`, `menuitem_hilight_text`, `menuitem_hilight_border`, `menuseparator` |
| `osk_colors` | `hilight`, `pressed`, `button1`, `button1_border`, `button2`, `button2_border`, `text` |
| `gesture_colors` | `background`, `grid`, `line` |

### `gui`

Settings of the GTK interface: `enable_status_icon`, `minimize_to_status_icon`,
`minimize_on_start`, `autokill_daemon` (stop the daemon when the window is closed;
on by default only on a Steam Deck) and `news` (whether to show what is new in a
version, and the last one shown). Another interface should keep its own settings
somewhere else, and leave these as they are.
