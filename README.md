# SC Controller

[![SCC Linux CI](https://github.com/Patola/sc-controller-cc/actions/workflows/scc-linux.yml/badge.svg?branch=main)](https://github.com/Patola/sc-controller-cc/actions/workflows/scc-linux.yml)
[![Build and publish AppImages](https://github.com/Patola/sc-controller-cc/actions/workflows/appimage.yml/badge.svg?event=release)](https://github.com/Patola/sc-controller-cc/actions/workflows/appimage.yml)

User-mode driver, mapper and GTK3 based GUI for Steam Controller, DS4 and many other controllers.

[![screenshot1](docs/screenshot1-tn.png?raw=true)](docs/screenshot1.png?raw=true)
[![screenshot2](docs/screenshot2-tn.png?raw=true)](docs/screenshot2.png?raw=true)
[![screenshot3](docs/screenshot3-tn.png?raw=true)](docs/screenshot3.png?raw=true)
[![screenshot3](docs/screenshot4-tn.png?raw=true)](docs/screenshot4.png?raw=true)

> [!IMPORTANT]
> **DualShock 4 or DualSense over Bluetooth? Do not let Steam use it at the same time.**
> Quit Steam, or [start it so that it ignores the controller](#keep-steam-away-from-playstation-controllers).
> Otherwise both programs act on the controller, and the touchpad moves the
> pointer and clicks, whatever your profile says. Turning off *PlayStation
> Controller Support* in Steam does **not** help.

## Features
- Allows to setup, configure and use the Steam Controller without ever launching Steam
- Connect multiple controllers at the same time, each with its own remembered profile
- Supports profiles switchable in GUI or with controller button
- Stick, Pads and Gyroscope input
- Steam Controller 2 (2026) support, including its capacitive stick-touch and grip sensors — bind actions to them directly, or use them as conditions in mode-shift combinations
- Haptic Feedback and in-game Rumble support
- OSD, Menus, On-Screen Keyboard for desktop *and* in games.
- Automatic profile switching based on active window.
- Macros, button cycling, rapid fire, modeshift, mouse regions, …
- Emulates Xbox360 controller, mouse, trackball and keyboard.

Based on [Standalone Steam Controller Driver](https://github.com/ynsta/steamcontroller) by [Ynsta](https://github.com/ynsta).

## Using multiple controllers

SC Controller can drive several controllers at once — Steam Controllers (v1 and
v2), a DualShock 4 and others can all be connected together.

- **One window, two bars: pick the controller, then its profile.** Just connect
  them: a controller-selector bar lists every connected controller (by type,
  numbered when you have more than one of the same model) together with its
  current profile; choosing one shows it on the big controller image, and a
  second bar sets that controller's profile. There is no separate window per
  device. The controller that connected *first* is the primary one — it is the
  one drawn by default and the target when a command (a menu, the OSD) does not
  name a specific controller.
- **Each controller keeps its own profile.** Selecting a controller and setting
  a profile applies only to that controller. The choice is remembered and
  restored automatically the next time that controller connects, so you do not
  have to re-pick it every session.
- **Disconnecting is safe.** Turning one controller off (or letting it go idle)
  leaves the window and the other controllers untouched; when it comes back it
  returns to its remembered profile.

![SC Controller with three controllers connected](docs/multiple-controllers.jpg?raw=true)

*Two Steam Controller v1s and a Steam Controller v2 connected at once: the
selector at the top lists each controller — numbered when there are duplicates —
alongside its current profile.*

### Telling controllers apart

How a controller is identified — and therefore which remembered profile and
per-controller settings it gets — is governed by **Use Serial Numbers to
Identify Controllers** in *Settings*:

- **Off (default):** controllers are identified by connection order (first
  connected, second connected, …). This is simplest for a fixed setup, but if
  you change which controller powers on first they will swap profiles.
- **On:** each controller is identified by its own hardware serial number, so
  its profile and settings follow the physical device no matter what order
  things connect in.

Turn this **on** when you regularly use more than one controller — especially
two of the same model, such as two Steam Controllers — and want each to reliably
keep its own profile.

### Keep Steam away from PlayStation controllers

A DualShock 4 or DualSense **cannot be claimed exclusively over Bluetooth**, and
this is worth knowing before you conclude something is broken.

Steam Controllers are taken exclusively: SC Controller claims the USB interface,
which detaches the kernel driver, and nothing else can reach the device. Over
Bluetooth a DS4/DS5 is reached through `/dev/hidrawN` instead — and hidraw
allows **several readers at once**. If Steam is running, Steam and SC Controller
both receive every report and both act on it. There is no way for us to lock
Steam out, and turning off *PlayStation Controller Support* in Steam's settings
is not enough: Steam goes on using the controller to move the pointer.

What that looks like in practice, and it does not look like a conflict:

- the touchpad moves the pointer with an acceleration and glide you never
  configured, whatever the pad is actually bound to
- clicking the touchpad produces a mouse button instead of your binding, and
  rebinding it changes nothing
- your own bindings *do* work — so the controller seems half-configured rather
  than contested

There are three ways around it:

- **Quit Steam** while you use the controller with SC Controller.
- **Tell Steam to ignore these controllers.** Quit Steam, then start it with this
  command:

  ```bash
  env SDL_HIDAPI_IGNORE_DEVICES=0x054c/0x05c4,0x054c/0x09cc,0x054c/0x0ce6 SDL_GAMECONTROLLER_IGNORE_DEVICES=0x054c/0x05c4,0x054c/0x09cc,0x054c/0x0ce6 steam
  ```

  The numbers stand for both models of the DualShock 4 and for the DualSense. It
  was tested with the second model (`054c/09cc`) and the DualSense. It lasts until
  Steam is closed. To have it every time, put everything before `steam` in front of the
  command in the menu entry that starts Steam. Games started from that Steam get
  the same list, so they may ignore the controller itself too; they can still use
  the gamepad that SC Controller emulates.
- **Connect the controller by USB.** SC Controller claims the USB interface, which
  takes the device away from Steam too.

## Relationship to sc-controller

This project is a hard fork of [C0rn3j/sc-controller](https://github.com/C0rn3j/sc-controller) and the two have diverged. **Configurations, profiles and menus are not portable between them, in either direction.**

They name the same inputs differently: this fork calls the left stick `STICK` and the touchpads `LEFT`/`RIGHT`, while upstream renamed them `LSTICK`, `LPAD` and `RPAD`. Some mismatches are loud — a menu that refuses to open because the daemon does not recognise `LSTICK` — and some are quiet, because `LPAD` and `RPAD` are real button names here, so a setting meaning *left touchpad* upstream is read as *left pad button* here and simply does nothing.

This fork reads upstream's `LSTICK` as `STICK` when loading a controller's menu settings, because that one case stopped an OSD menu from opening at all. No other translation is attempted: translating names that are valid but mean something different here would quietly rebind controls rather than report a problem.

The two can be **installed side by side**: as of v0.6.1.0 this fork shares no file, command, configuration directory or AppStream identity with upstream. Its settings live in `~/.config/scc-cc`, its commands are `sc-controller-cc`, `scc-cc-daemon` and `scc-cc-osd-*`, and its data is under `/usr/share/scc-cc`.

If you used an earlier version, your settings are copied from `~/.config/scc` to `~/.config/scc-cc` the first time you run this one. The old directory is left where it is, because upstream still uses it. Changes made on either side after that do not follow across — the profiles are not interchangeable anyway.

## Environment variables

### `SCC_CC_NOGAMEPAD` — run without the emulated gamepad, for one run

By default the daemon creates a virtual Xbox 360 pad, which is what games
actually read. **There is now a setting for this**: *Emulate a Gamepad*, in
the settings dialog, which is the right place to turn it off for good.

The variable overrides that setting for a single run, without editing the
configuration:

```sh
SCC_CC_NOGAMEPAD=1 scc-cc-daemon start
```

Either way, keyboard and mouse emulation keep working, so keyboard/mouse
bindings behave normally. Bindings that target gamepad buttons or axes go
nowhere — they are silently discarded, not reported as errors. Input handling
is untouched: your controllers are read exactly as before.

Two things to know:

- **The value is never read, only its presence.** `SCC_CC_NOGAMEPAD=0` and
  `SCC_CC_NOGAMEPAD=` (empty) disable the gamepad just as `=1` does. To get the
  gamepad back, *unset* the variable rather than setting it to `0`. The GUI
  setting has no such trap.
- **Turning the setting on or off needs the daemon restarted**, because the
  virtual device is created once at startup. The settings dialog says so when
  you change it.

Choosing *which* device to emulate — a DualShock 4 or DualSense rather than an
Xbox 360 pad — is not implemented yet; see `TODO.md`.

### Debugging variables

Both only add logging; neither changes behaviour. Any non-empty value enables
them, including `0`.

- `SCC_CC_HAPTIC_DEBUG` — logs every haptic report sent to a Steam Controller 2,
  and the raw force-feedback effects arriving from games.
- `SCC_CC_GYRO_CALIB` — dumps raw gyroscope and accelerometer readings next to
  the angles they integrate to, for calibrating a controller's IMU.

## Like what I'm doing?

You can check out the ways to donate on [my website](https://rys.rs/donate), or just go straight to my [Ko-Fi](https://ko-fi.com/martinrys).

Donation links for kozec, who is the original developer, can be found on the [old upstream repository](https://github.com/kozec/sc-controller?tab=readme-ov-file#like-what-im-doing).

## Packages

[![Packaging status](https://repology.org/badge/vertical-allrepos/sc-controller.svg?exclude_unsupported=1)](https://repology.org/project/sc-controller/versions)

Linux:
  - **Arch Linux:** Found in official [extra](https://archlinux.org/packages/extra/x86_64/sc-controller/) repository and [AUR/sc-controller-git](https://aur.archlinux.org/packages/sc-controller-git/)
  - **Ubuntu (24.04-noble, 26.04-resolute):** Packaged as AppImage in [GitHub releases](https://github.com/Patola/sc-controller-cc/releases), ***which may also run fine on other operating systems - noble image is currently the most compatible one***
  - **Gentoo:** Packaged as [game-util/sc-controller](https://packages.gentoo.org/packages/games-util/sc-controller)
  - **Void Linux:** Packaged as [sc-controller](https://github.com/void-linux/void-packages/blob/master/srcpkgs/sc-controller/template) - Run `xbps-install -S sc-controller` in a terminal, points to archived Ryochan7's fork at the time of writing
  - **Others:** You can attempt to use one of the AppImages (try all, AppImages built on older distributions tend to work better), or a package meant for your parent distribution if applicable. Flatpak is planned.

### AppImage: install the udev rules

The AppImage is self-contained but **cannot install the udev rules** it needs (those live in a system directory). Without them your user can't access the controller and SC Controller can't create the virtual gamepad (`/dev/uinput`), so a detected controller appears to "do nothing". Distro packages install these rules for you; **AppImage users must do it once, by hand:**

1. Download `69-sc-controller-cc.rules` from the [latest release](https://github.com/Patola/sc-controller-cc/releases/latest).
2. Copy it into place — this needs `sudo`:
   ```sh
   sudo cp 69-sc-controller-cc.rules /etc/udev/rules.d/69-sc-controller-cc.rules
   ```
3. Reload and re-apply the rules:
   ```sh
   sudo udevadm control --reload-rules && sudo udevadm trigger
   ```
4. Unplug and replug the controller (or its wireless dongle) — or reboot.

Only the AppImage needs this; the Arch and other distro packages already ship these rules. **The Steam Deck doesn't need it either** — SteamOS already ships udev rules for Steam devices, so the AppImage works out of the box there.

Windows:
  - It should be possible to get it running as per the [wiki](https://github.com/C0rn3j/sc-controller/wiki/Running-SC-Controller-on-Windows), but this is untested and might be broken, report a bug if so


## Building the package by yourself

### Dependencies
  - Python 3.11+
  - GTK 3.24+
  - [PyGObject](https://live.gnome.org/PyGObject)
  - [python-gi-cairo](https://packages.debian.org/sid/python-gi-cairo) and [gir1.2-rsvg-2.0](https://packages.debian.org/sid/gir1.2-rsvg-2.0) on Debian-based distributions (included in PyGObject elsewhere)
  - [setuptools](https://pypi.python.org/pypi/setuptools)
  - [python-evdev](https://python-evdev.readthedocs.io/en/latest/)
  - [python-pylibacl](http://pylibacl.k1024.org/)
  - [python-vdf](https://pypi.org/project/vdf/)
  - [python-libusb1](https://github.com/vpelletier/python-libusb1)
  - [python-ioctl-opt](https://pypi.org/project/ioctl-opt/)
  - [gtk-layer-shell](https://github.com/wmww/gtk-layer-shell)

### Via Python into a local build directory
  - ~~Download and extract [latest release](https://github.com/Patola/sc-controller-cc/releases/latest)~~ .zip releases without .git directory are currently broken - tracked upstream in [C0rn3j/sc-controller#50](https://github.com/C0rn3j/sc-controller/issues/50)
  - Clone the repository `git clone https://github.com/Patola/sc-controller-cc.git` and navigate into it: `cd sc-controller-cc`
  - `python3 -m build --wheel`
  - `python3 -m installer --destdir="./build" dist/*.whl`
  - Run the app via: `SCC_CC_SHARED="${PWD}" PYTHONPATH="./build/usr/lib/python3.12/site-packages" PATH="${PWD}/build/usr/bin:${PATH}" ./build/usr/bin/sc-controller-cc`

### Via Docker
A test build with Docker can be created using the following way:

```bash
docker build -o build-output --build-arg BASE_CODENAME=noble .
```

### Via Python venv through run.sh
  - ~~Download and extract [latest release](https://github.com/Patola/sc-controller-cc/releases/latest)~~ .zip releases without .git directory are currently broken - tracked upstream in [C0rn3j/sc-controller#50](https://github.com/C0rn3j/sc-controller/issues/50)
  - Clone the repository `git clone https://github.com/Patola/sc-controller-cc.git` and navigate into it: `cd sc-controller-cc`
  - Optionally checkout a branch or a tag, like `python3`(default) or `v0.4.9.8.8`
  - Execute `./run.sh`, this automatically builds the project into a venv called `.env`, activates it and runs sc-controller-cc, which in turn runs scc-cc-daemon if one does not run already
  - If you are debugging an issue, running `./run.sh daemon` first will launch the daemon in debug mode, allowing you to launch sc-controller in another terminal with `./run.sh`

### Regenerating controller artwork (for contributors)

Some SVG assets under `images/` are **generated** from source drawings by scripts
in `tools/`, so edit the source and rerun the script rather than hand-editing the
committed output. All scripts run from the repository root and optimise their
output with [`svgo`](https://github.com/svg/svgo) when it is on `PATH` (optional;
without it the SVGs are just left un-minified). The `svgo` config
(`tools/svgo.config.js`) deliberately preserves the element ids, `<rect>`
geometry, `viewBox` and `display:none` layers that the GUI relies on.

- **`tools/gen_sc2_image.py`** — builds the Steam Controller v2 GUI artwork
  (`images/controller-images/sc2.svg`, the face-button glyphs and side-panel
  icons) from the traced sources in `tools/` (`sc2-source.svg`, `sc2-assets/`).

- **`tools/gen_binding_display.py`** — builds the per-controller *Display Current
  Bindings* templates in `images/binding-display/<gui-background>.svg`. Instead of
  a hand-drawn asset per controller, it derives each template straight from that
  controller's GUI drawing (`images/controller-images/<name>.svg`): it scales the
  drawing into the OSD canvas, recolours it into the binding-display palette
  (green outlines over two greys on a dark backdrop) and drops a marker ring at
  each control's `AREA_*` anchor so the binding boxes can draw connector lines to
  them. The OSD then picks the file up automatically via the controller's gui
  `background` name (see `scc/osd/binding_display.py`, `_resolve_image`).

  To add a controller: give it an entry in the script's `CONTROLLERS` table (its
  source drawing + which `AREA_*` anchors each binding box points at) and a
  matching box layout in `LAYOUTS` in `scc/osd/binding_display.py`, then rerun the
  script. Controllers that share a physical control set can share a layout.
