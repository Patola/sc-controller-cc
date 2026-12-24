# Changelog

This changelog starts at **v0.6.0.8**.

sc-controller-cc began as a fork of [C0rn3j/sc-controller](https://github.com/C0rn3j/sc-controller)
intended to be merged back. While that was the goal there was no reason to keep
a changelog of our own: the changes were a pull request, and upstream's history
was the history that mattered. That pull request was closed, development moved
to this repository's `main` branch, and the two projects have diverged — this
one now carries Steam Controller 2 support, working gyroscope support across
several controllers, and a haptics implementation that upstream does not have.

An independent project needs its own record of what changed and when, so this
file begins with the first release made after that split.

Earlier releases are documented on their
[GitHub release pages](https://github.com/Patola/sc-controller-cc/releases),
from v0.6.0 onward. They are not reproduced here; backfilling notes written for
a different purpose would give a false impression of a continuous record.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
Version numbers followed the upstream release they diverged from, with a
fourth component for this fork's own releases. From **0.6.1.0** the third
component moves when this project makes a change of its own that is big enough
to warrant it — starting with the release that stopped sharing a namespace
with upstream. The numbers no longer track upstream's.

## [0.6.1.4] - 2026-12-24

Repairs the on-screen keyboard, which had been broken since v0.6.1.0, and a
number of places where editing a binding changed or lost it.

### Changed

- **Buttons bound to the scroll wheel now scroll the other way.** "Wheel up"
  scrolled down and "wheel down" scrolled up, whether picked in the editor or
  imported from Steam. If you had swapped the two to work around that, swap
  them back. Pads, sticks and the horizontal wheel are not affected.

- **`;` binds less tightly than `and` in actions.** `a and b ; c` now means a
  and b together, then c. No profile we could find mixes them in a way that
  changes.

### Fixed

- **The on-screen keyboard works again.** Renaming the package in v0.6.1.0
  missed nine names. The keyboard failed while preparing its button hints, and
  on the DS4 and DS5 before it took the controller; "Edit Bindings" in the OSD
  menu opened no window; "Display Current Bindings" could show another
  controller's bindings; and the auto-switcher started again after its last
  rule was removed.

- **Opening an on-screen keyboard binding no longer erases it.** "Hide
  Keyboard" and the others were shown as "None", and OK saved that.

- **A key the virtual keyboard cannot send no longer jams the controller.**
  Pressing one stopped all later input, the mouse included, until the daemon
  was restarted. It is now skipped, with a warning naming the key.

- **The Stop button on the "Key or Button" page stops playback.** It wrote a
  key that desktops read as "Cancel". Bindings made with it have to be picked
  again. Print Screen can be sent now too.

- **The output lists for sticks, pads and the gyro show what is in use.** They
  showed the first entry even when the binding was something else, and that
  entry could then not be chosen. Opening a binding could also rewrite it, for
  instance by reversing a stick's Y axis.

- **"Preview Changes Immediately"** works inside mode shift, ring and macro
  editors, where it raised an error, and no longer undoes Clear.

- **Editing what pressing the right stick does** updates the picture at once.

- **Backslashes in names no longer double** every time a profile is saved, and
  an empty action no longer stops a profile from loading.

### Internal

- The HID descriptor parser is a new one, written from the specification,
  because part of the old one came from code without a licence. Controllers
  with their own driver do not use it. Another HID device that has a wheel may
  need to be registered again.

- `sccprofile`, an MIT-licensed library that reads and writes profiles, is
  installed alongside the program. It is written independently of `scc_cc` and
  is the first piece of the Qt6 interface. Nothing uses it yet.

- The action language is now specified in `docs/action-grammar.md`, and
  `docs/qt-interface-notes.md` records mistakes the Qt6 interface must avoid.

### Tested

The on-screen keyboard's hints, "Edit Bindings" and its bindings, the output
lists, the preview, the Stop button and the unsupported-key fix were tested on
a controller. The rest is covered by automated tests only, including the new
wheel direction, the DS4 and DS5 keyboard setup, "Display Current Bindings"
with several controllers and the auto-switcher fix.

## [0.6.1.3] - 2026-12-23

The last GTK3-era milestone before the interface is rebuilt. Nothing here
changes how controllers behave; the work is in the tray, the toolkit debt and
the tooling.

### Changed

- **The tray icon no longer depends on AppIndicator.** It speaks
  StatusNotifierItem and DBusMenu directly over D-Bus, the same protocols
  AppIndicator speaks, so a panel cannot tell the difference. The reason to
  change is that AppIndicator links GTK3 and has no GTK4 build, while this
  implementation carries no toolkit at all and will outlive whatever the
  interface is written in next. `STATUS_BACKEND=AppIndicator` still selects
  the old one.

- **The About window no longer asks for donations on someone else's behalf.**
  It said "If you like what I am doing, you can become a supporter", in the
  first person, linking the maintainer of the project this was forked from.
  This fork asks for nothing and says so; the links stay, attributed to the
  people whose work this is built on.

### Fixed

- **A deprecated `GtkAlignment`, a deprecated `GtkButtonBox` and a stock
  button** are gone, together with `Gdk.Screen.width()/height()` in the OSD.
  All four are removed in GTK4; the stock button would have rendered its stock
  id, `gtk-close`, as its own label.

### Internal

- `tools/lean_test_run.py` runs the suite with the modules a development
  machine has and CI does not, which until now was re-improvised each time and
  had gone wrong at least once by silently testing an installed copy instead of
  the working tree.

- `tools/gen_sc2_image.py` refuses to overwrite artwork it cannot reproduce.
  It used to revert hand-drawn triggers, grips and panel icons silently, which
  nearly shipped as a regression.

- `tools/glade_to_gtk4.py` converts the interface files as far as that can be
  automated. Kept for reference; see below.

### A note on direction

The plan had been to port to GTK4 first and to Qt6 later. Measuring the work
showed almost nothing survives that intermediate step: the interface files
would be converted once for GTK4 and thrown away for Qt, and the only pieces
that outlive it -- the tray backend and the deprecation cleanup -- are already
done and in this release. So GTK4 is skipped. The next interface will be Qt6,
and this release is the point the current one is known to be in good shape.

## [0.6.1.2] - 2026-12-23

Finishes the icon work v0.6.1.1 started, and takes the Steam Controller v2
drawing down to a size that sits with the rest of the GUI.

### Changed

- **The Steam Controller v2 drawing is 80% of its previous size.** It was
  685x538 against 446x345 for every other controller, and its canvas began at
  y=-45 rather than 0 — headroom added by hand when the triggers were drawn,
  because they sit above the bumpers and fell outside the generated canvas.
  Extending the canvas upwards to show them pushed the whole drawing down.

  Everything scales together: the canvas, the headroom, the hit-test areas and
  the face-button glyphs that are cut to those areas.

  The drawing is still 1.23x the others, deliberately. The v2 carries more
  controls than the controllers it sits beside, and cramming them into the
  smaller canvas would cost more in usability than the inconsistency costs in
  looks.

- **The daemon status icons in the window header are ours now.** v0.6.1.1
  replaced the application icon and the tray icons but missed this third set,
  loaded by path rather than by theme name, so the header still showed
  upstream's artwork beside our own icons everywhere else. They are the same
  badge the tray carries — same colours, same glyphs — without the controller,
  which is what fails first at header-button size.

### Fixed

- **The window icon is the application icon again.** It was overwritten with
  the daemon status image on every status change, so the window identified
  itself with a status light rather than with the application. Status is still
  shown, immediately beside it, in the header. Mostly invisible on Wayland,
  where the compositor resolves the icon from the desktop entry, but it is the
  window icon on X11 and anywhere else that reads it directly.

## [0.6.1.1] - 2026-12-19

A visual release. SC Controller CC now has artwork of its own, so it is
finally distinguishable from sc-controller at a glance as well as on disk.

### Added

- **An application icon of our own.** The icon shipped since the fork was
  upstream's design in upstream's palette, which made the two programs
  indistinguishable in a launcher, a dock or an alt-tab list — the last piece
  of shared identity left after v0.6.1.0 separated everything else. The new
  one is a Steam Controller and Xbox controller hybrid in three-quarter view,
  the hybrid being deliberate: this program drives more than Valve's hardware.

- **Redesigned tray icons, and a 16px size.** The status icons were still
  upstream's glossy discs, so the project carried two unrelated designs at
  once. They also encoded state purely as colour. The new set separates the
  two jobs: a neutral grey controller says which application this is, and a
  coloured badge says what the daemon is doing — green alive, red dead, orange
  error, blue unknown. Each badge has a distinct shape as well as a distinct
  hue, so the state is readable without colour vision.

  Icons are now installed at 16px as well as 24 and 256. 16 is the smallest
  size icon themes commonly carry, so without it a small panel was left
  downscaling the 24px image.

### Changed

- **Environment variables are now `SCC_CC_*`**, completing the namespace split:
  `SCC_NOGAMEPAD` becomes `SCC_CC_NOGAMEPAD`, `SCC_SHARED` becomes
  `SCC_CC_SHARED`, and likewise for the debugging variables. The old names are
  not read.

  Mostly consistency, but `SCC_SHARED` was a real hazard: exporting it for
  sc-controller also pointed *this* program at that installation's data
  directory, so it would load the other project's interface files. It is the
  one name two installed copies could genuinely collide on, since environment
  variables are inherited rather than installed.

### Fixed

- **`daemon.sh` starts the daemon again.** It had pointed at a script deleted
  during the namespace split, so the helper failed outright; it now runs the
  daemon module.

- **`./run.sh` can test icon changes.** Icons are installed as data files, so
  running from a build tree put them in a prefix nothing searches: the icon
  theme never saw anything the script had just built, and the window and tray
  fell back to whatever an installed package had left behind. Rebuilding an
  icon looked like it did nothing at all. Note that the window and tray icons
  on Wayland are resolved by the compositor and the panel rather than by this
  program, so those two still require the icons to be installed.

- **`custom.py` works again, and says so when it cannot.** The optional custom
  action loader used Python's `imp` module, removed in Python 3.12 — so on any
  current interpreter the feature failed with `No module named 'imp'` before it
  ever reached the user's file. It now uses `importlib`, carries on without the
  module rather than refusing to start if it is broken, and explains what to
  change when the file still imports `scc` instead of `scc_cc`.

  That last warning matters even when the import *succeeds*: on a machine with
  sc-controller also installed, `import scc` quietly pulls a different
  program's code into this one.

## [0.6.1.0] - 2026-12-17

**This release makes SC Controller CC a separate application.** It no longer
shares a name, a command, a configuration directory or an identity with
sc-controller, and the two can be installed and run side by side. The version
jumps to 0.6.1.0 to mark it: this is the point where the fork stops being a
variant of upstream's layout and becomes its own program.

Nothing about your controllers changes. Your settings are migrated for you.

### Changed

- **SC Controller CC can now be installed alongside sc-controller.** The two
  shared a configuration directory, a data directory, every command name, the
  desktop entry, the AppStream identity, the udev rules file and the status
  icons — so installing this fork meant removing upstream, and running both
  meant two daemons fighting over one control socket. They now share nothing:

  | | was | is |
  | --- | --- | --- |
  | settings | `~/.config/scc` | `~/.config/scc-cc` |
  | data | `/usr/share/scc` | `/usr/share/scc-cc` |
  | GUI | `sc-controller` | `sc-controller-cc` |
  | daemon | `scc-daemon` | `scc-cc-daemon` |
  | CLI | `scc` | `scc-cc` |
  | OSD helpers | `scc-osd-*` | `scc-cc-osd-*` |
  | package | `sccontroller` | `sccontroller-cc` |

  **Your settings are copied over automatically** the first time you run this
  version. The old directory is left alone, because upstream still uses it;
  changes made on either side afterwards do not follow across, which is correct
  given the profiles are not interchangeable.

  The Arch package no longer conflicts with `sc-controller`.

- **Custom action modules need one edit.** If you have written a
  `~/.config/scc/custom.py` — an optional feature most people have never used
  — it must move to `~/.config/scc-cc/custom.py` (the migration does this for
  you) and any `import scc` inside it becomes `import scc_cc`. The Python
  package was renamed because two installations cannot both provide a
  top-level `scc`.

## [0.6.0.13] - 2026-12-16

**The same code as v0.6.0.12, which shipped without any AppImages.** If you
install from an AppImage and wanted v0.6.0.12, this is the release to take; if
you install from the Arch package, `package.nix` or source, v0.6.0.12 was
complete and this changes nothing for you.

### Build

- **Docker Hub pulls are authenticated.** Four consecutive v0.6.0.12 build
  attempts died on `429 Too Many Requests` pulling the AppImage builder image —
  four attempts, four different bases. The anonymous pull limit is counted per
  IP and GitHub's runner IPs are shared with everyone, so it was never going to
  drain on retries.
- **One unshipped base can no longer cancel the release.** The build matrix had
  no `fail-fast` setting and the release job depends on it, so a single failing
  leg cancelled the other nine — including both AppImages that actually ship.
  Every base except the released one is now marked experimental, as the test
  matrix already did.

## [0.6.0.12] - 2026-12-16

### Added

- **"Emulate a Gamepad" setting.** Running without the virtual Xbox 360 pad —
  for keyboard and mouse only — was reachable solely through the undocumented
  `SCC_NOGAMEPAD` variable. It is now a checkbox in the settings dialog, beside
  *Enable Rumble Support*. It defaults to on, so nothing changes unless you
  turn it off, and toggling it asks you to restart the daemon, because the
  virtual device is created once at startup. Rumble is greyed out while the
  pad is off, since rumble reaches games through that pad. `SCC_NOGAMEPAD`
  still works, as an override for a single run.

### Fixed

- **A failing scheduled task no longer takes the daemon with it.** The
  scheduler ran its tasks without any exception handling, and it is one of the
  daemon's two mainloops — so any mistake reachable from a scheduled callback
  became a total outage rather than a log line, with a symptom nowhere near
  its cause. Failures are now logged (in full the first time, then counted, so
  a repeating one cannot bury the log) and the daemon carries on. `Ctrl-C` and
  shutdown still work.
- **The daemon no longer destroys the error it is reporting.** Its control
  protocol is line-oriented, and three error paths wrote a full traceback into
  it — so a client received the traceback's first line, with the cause
  stripped off, and the rest was parsed as unrelated protocol messages. The
  traceback now goes to the daemon log, whole, and the client gets one
  displayable line. This is why issue #22 arrived with an empty traceback; it
  does not fix that bug, but it should make the next report of it actionable.

## [0.6.0.11] - 2026-10-11

A single-bug release.

### Fixed

- **`SCC_NOGAMEPAD` no longer kills the daemon.** The undocumented variable
  that runs without the emulated gamepad left the daemon with no gamepad
  object at all rather than an inert one. Nothing noticed until a routine
  housekeeping task touched it a second after startup; the resulting error
  escaped the scheduler, which does not guard its callbacks, and took the
  daemon down with it — just as controllers were being acquired. It presented
  as "cannot acquire my Steam Controller", with nothing pointing at the output
  device. Choosing the output device no longer affects input handling.

### Documentation

- **`SCC_NOGAMEPAD` is documented**, in a new *Environment variables* section
  of the README, together with the `SCC_HAPTIC_DEBUG` and `SCC_GYRO_CALIB`
  debugging variables. It notes that the variable is provisional: it is
  intended to become a GUI setting, alongside a choice of which device to
  emulate, and may be removed once that lands.

## [0.6.0.10] - 2026-08-14

A second audit pass from **Sergio Correia** (sergio@correia.cc), who found and
fixed eight further defects; reviewed and regression-tested here. One of his
patches was taken in part, noted in its commit message. Alongside those, a
configuration-loss bug that had been quietly destroying settings.

### Fixed

- **An interrupted save no longer destroys every setting.** The configuration
  was written in place, so anything killing the process mid-write left
  truncated JSON — and the next start "recovered" from that by overwriting the
  file with defaults, keeping no copy. Settings are now written atomically,
  and a configuration that cannot be read is preserved as
  `config.json.broken.N` instead of discarded.
- **Unmapped buttons no longer press the right stick.** On a HID controller
  configured by JSON, every input bit the configuration did not name was
  mapped to bit 31 — which is a real button, `RSTICKPRESS`.
- **The haptic Effect chooser stays available when no controller is
  connected.** Opening a pad's configuration with the controller switched off
  hid the whole Effect row, because "no controller attached" was treated as
  "controller that cannot play effects".
- **Actions replaced over the IPC socket work.** Every button press through a
  replaced action raised TypeError, and a button held while the replacement
  was installed could leave its key stuck down.
- **A stalled controller no longer takes every other one down with it.** The
  USB retry path queued a malformed entry, which crashed the mainloop that
  serves all controllers.
- **Stronger haptic clicks keep their effect.** Scaling a haptic up — the
  firmer click at the edge of a pad — reset it to a plain click and multiplied
  its frequency by a million, so tones and sweeps lost their character.
- **Mode shifts triggered by a stick work.** Conditions on `STICK` read the
  left *pad* instead, and conditions on `RSTICK` never matched anything.
- **The RemotePad driver no longer runs analog handling for button events**, a
  missing `break` between two switch cases.
- Undefined behaviour in the HID decoder's button mapping, a crash in the
  `Replace:`/`Lock:` error path, a race between the daemon's subprocess
  supervisor and shutdown, and a CemuHook call passing one argument too many.
- **A missing kernel header now says so.** Importing without kernel headers
  and without the bundled copy failed with `FileNotFoundError` on a path
  nobody had asked for; it now names what it looked for and how to fix it.
- "Minimize to status icon instead closing" reads "instead of closing".

### Packaging

- `package.nix` builds again: its test gate failed in the Nix sandbox because
  a test re-imported `scc` in a child interpreter that picked up the source
  tree instead of the installed package. Fixed in the test.
- `scripts/nar-hash.py` computes the `fetchFromGitHub` hash for `package.nix`
  on machines without nix, self-testing against a hash nix itself produced.

## [0.6.0.9] - 2026-08-14

### Security

A security audit and fix series contributed by **Sergio Correia**
(sergio@correia.cc), who found and fixed all of the following. Reviewed and
hardware-tested here; two patches were amended (noted in their commit messages),
everything else landed as submitted.

- **Heap overflow in the Steam Controller Bluetooth driver.** Long-packet
  reassembly took a 4-bit packet number straight from the incoming report and
  used it as a write offset into a 256-byte buffer. Packets numbered 14 and 15
  wrote 16 and 34 bytes past the end of it, corrupting adjacent heap data, from
  a value a paired device chooses.
- **The IPC socket was world-accessible.** The daemon set `umask(0)` after
  daemonizing, and applied `chmod 0600` to its control socket only *after* it
  had started accepting connections. Any local user could connect during that
  window -- and the socket accepts commands that run shell actions.
- **Shell injection on daemon restart.** `os.system()` was called with an
  unquoted `sys.argv[0]`.
- **Arbitrary file loading over IPC.** The `Profile:` and `Selected:` commands
  accepted any filesystem path, so a socket client could have an
  attacker-controlled file loaded as a profile or menu -- and profiles may
  contain `shell()` actions. Paths are now confined to the known profile and
  menu directories, and `Replace:` no longer accepts `shell`, `profile`,
  `restart`, `exit` or `turnoff`, including nested inside compound actions.
  (This last filter is defence in depth rather than a boundary: `type()` and
  `button()` must keep working for `Replace:` to have a purpose. The boundary
  is the socket's permissions.)
- **Out-of-bounds reads from malformed HID reports.** The `CLAMP` macro in the
  HID decoder expanded to its own argument -- it never clamped anything -- and
  axis values were read from a report without checking the offset against the
  report's length. Both fixed; the DualShock 4 and DualSense axis parameters
  were recalibrated to suit a `CLAMP` that now works, verified as producing
  bit-identical output across the full input range.
- **Scheduler task ordering.** `Task.__lt__` was missing its `return`, so it
  always compared as false and the priority queue ordered tasks arbitrarily.

### Fixed

- **OSD menu navigation with a stick.** Nudging the stick scrolled far too
  fast, and holding it fully deflected stopped the list dead. Both were the
  same fault: menus feed the stick and the d-pad into one pacer, so the d-pad
  sitting at rest kept cancelling the repeat the stick was driving. Movement
  then happened only on changes — once per controller report — and stopped
  entirely once the stick was held still. Each input is now tracked
  separately and the one deflected furthest wins.
- **The DualSense's sticks rest at centre.** Released sticks sat at roughly
  1500 of 32767 instead of 0, so a menu or a bound mouse drifted on its own.
  The deadzone was too narrow over USB and absent entirely over Bluetooth.
- **A stalled USB control write is reported.** It was discarded silently,
  which made a controller that had stopped accepting commands look like one
  that was simply ignoring the configuration.
- **Gyroscope orientation works on a wired DualSense.** Absolute gyro,
  lean-to-turn and tilt all read the controller's orientation, and over USB
  that orientation was three raw accelerometer components rather than angles:
  the yaw axis answered to roll, pitch ran backwards, and yaw itself could not
  work at all, gravity being no reference for rotation about itself. The wired
  path now integrates the gyro exactly as the Bluetooth path and the
  DualShock 4 already did.
- **Absolute-mode gyro axes on the DualSense point the right way.** Yaw and
  roll came out reversed on both transports, because the driver negated its
  angular rates before the mapper -- which reads them through a sign table
  shared with the DualShock 4. Relative mode was unaffected and looked
  correct, which is what hid this.
- **The d-pad navigates OSD submenus.** In menus like "All profiles" it did
  nothing, while the stick worked there and the d-pad worked in the menu
  above it. A submenu reuses its parent's input lock and so skipped the step
  that enabled d-pad control.

## [0.6.0.8] - 2026-08-11

Two headline areas: the Steam Controller 2's haptics go from a single fixed
click to real continuous rumble plus tones, sweeps and firmware effects; and
the DualShock 4 over Bluetooth becomes properly usable.

### Added

- **HD rumble on the Steam Controller 2.** The driver drives the controller's
  linear-resonant actuators continuously through its own rumble report instead
  of emulating rumble as a train of clicks. A game's heavy and light rumble
  motors reach the left and right actuators separately, so they feel different
  rather than identical.
- **Three haptic effect types on the Steam Controller 2**, choosable per
  binding alongside the existing click: **Tone** (frequency, duration and an
  optional LFO), **Sweep** (a logarithmic glide between two frequencies) and
  **Preset** (the 16 effects baked into the controller's firmware, by name).
- **Touchpad clicks produce a haptic click** on the Steam Controller 2, on
  press and on release, on whichever side was pressed.
- Haptic parameter rows pair a slider with a spin button sharing one value, so
  a range can be explored by feel or a value typed exactly.
- `SCC_HAPTIC_DEBUG=1` logs every haptic report and force-feedback effect as it
  is emitted.

### Changed

- **The application is called "SC Controller CC"** in its window title, About
  dialog, tray tooltip and desktop entry, and has its own application identity
  in AppStream metadata. Installation is unchanged: the commands are still
  `sc-controller` and `scc-daemon`, and configuration stays in `~/.config/scc`.
- **Trackball Mode is greyed out on a right stick**, where a ball provably
  cannot do anything — it models inertia on a surface you lift your finger
  from, and a self-centering stick has no equivalent.
- **The kernel's own input devices are claimed exclusively** for a DualShock 4
  or DualSense connected over Bluetooth. Opening the controller there does not
  displace the kernel driver the way a USB connection does, so its gamepad and
  touchpad nodes stayed live alongside ours.

### Fixed

- **The right stick works as a mouse on the DualShock 4 and DualSense.** Bound
  to Mouse, it drove the pointer in a small circle that sprang back to where it
  started. These controllers deliver their right *stick* in the slot others use
  for a right *touchpad*, and it was being treated as a touchpad — integrating
  position deltas, which cancel exactly on the return journey. Present in every
  release since v0.6.0.4. The same mistake left a right stick bound to a button,
  or used in a ring binding, doing nothing at all.
- **Sensitivity applies with Trackball Mode enabled.** With a ball in the chain
  the sensitivity sliders had no effect at all on a right stick.
- **Bluetooth reconnects work.** Re-pairing left the daemon holding the previous
  connection's file descriptors: the controller was still listed, delivered no
  input, and its touchpad jittered under the kernel's own handling. Three
  independent faults — a callback signature mismatch that could take the whole
  daemon down, a stale bookkeeping entry that permanently suppressed reconnects
  on that Bluetooth handle, and no recovery path when the pad simply vanished.
- **Haptic feedback strength responds to its slider.** The last byte of the
  haptic command is a signed value in decibels, not a 0–255 amplitude; it had
  been sent as an amplitude, so raising the slider did not reliably make
  anything stronger. The slider range is now mapped logarithmically onto the
  gain the firmware accepts.
- **The Strength and Period sliders reach their stated maximum.** Strength
  stopped at 32639 instead of 32767, capping its own range.
- **Saved bindings that use haptic feedback load correctly.** Opening one
  produced an editor with no action in it — output "None", feedback switched
  off, side reset — silently discarding the binding on OK. Effect settings now
  also survive a save-and-reopen, and any other change that rebuilds the editor.
- A **stale compiled extension left in the source tree** shadowed every rebuild,
  so fixes appeared to have no effect. `run.sh` clears them, and the loader
  warns when an older build is preferred over a newer one.
- `pytest` from the repository root no longer fails collection outright when a
  packaging build directory is present.

### Known issues

- **If Steam is running, turn off PlayStation Controller Support.** A DualShock
  4 or DualSense on Bluetooth cannot be claimed exclusively the way a Steam
  Controller can, so Steam and SC Controller CC both drive it at once. The
  symptoms do not look like a conflict: the touchpad glides with an
  acceleration nobody configured, its click gives a mouse button whatever you
  bind, and other bindings work fine. Connecting by USB avoids it. See the
  README.
- Audio streaming to the Steam Controller 2's actuators is not implemented.
- Haptic feedback on button presses is not offered.
- The DualShock 4 has no haptic support at all, despite having motors.
- On the DualShock 4 and DualSense a game's heavy and light rumble arrive
  averaged into one intensity, so they feel the same. Only the Steam Controller
  2 splits them.
- The DualSense's raw gyro scale constant is unverified and its orientation has
  no accelerometer fusion, so pitch and roll drift slowly during sustained
  motion.
- Verified on the Steam Controller 2 and the DualShock 4. The DualSense, Steam
  Controller v1 and Steam Deck have not been re-tested against this release.

[0.6.1.4]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.1.4
[0.6.1.3]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.1.3
[0.6.1.2]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.1.2
[0.6.1.1]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.1.1
[0.6.1.0]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.1.0
[0.6.0.13]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.0.13
[0.6.0.12]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.0.12
[0.6.0.11]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.0.11
[0.6.0.10]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.0.10
[0.6.0.9]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.0.9
[0.6.0.8]: https://github.com/Patola/sc-controller-cc/releases/tag/v0.6.0.8
