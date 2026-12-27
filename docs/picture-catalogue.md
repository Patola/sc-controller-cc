Picture catalogue
-----------------

What each picture shows, who made it and under which licence, for anyone who
wants to use, change or replace one. How the controller pictures work inside is
described in [controller-pictures.md](controller-pictures.md).

## Licence

**Everything in `images/` is under
[CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/), except some menu
icons.** None of it is under the GPL. [ADDITIONAL-LICENSES](../ADDITIONAL-LICENSES)
says so, and has since the first version that the original author published, in
April 2016.

CC0 gives up the author's rights as far as the law allows. The pictures can be
copied, changed and included in a program under any licence, MIT too, without
asking and without naming the author. It cannot be withdrawn.

- **Menu icons** in `images/menu-icons`: `buttons` and `media` are CC0. Many of
  those in `driving`, `items`, `system` and `weapons` are from
  [game-icons.net](https://game-icons.net) under CC BY 3.0. They can be used too,
  but their authors have to be named. The `LICENSES` file in each directory lists
  them and has to stay with the icons.
- **The source drawings of the Steam Controller 2**, `tools/sc2-source.svg` and
  `tools/sc2-assets/`, are not in `images/`. They are by Cláudio Sampaio, under
  the [MIT licence](../tools/sc2-assets/LICENSE).

A copyright licence does not cover trademarks. Some pictures show the marks of
others, such as the Steam logo or the PlayStation button symbols.

## Controller pictures

In `images/controller-images`. All are seen from the front, in flat greys with a
black outline. All are 446 by 345, except `sc2`, which is 548 by
430. "By" is who committed changes to the file, the main author first.

### `sc.svg`: Steam Controller (2015)
Rounded body with two grips. Two large round pads, the left one with a cross on
it, and one stick below the left pad. The grips are there but invisible until they
are highlighted. Used for the first Steam Controller, and for every controller
without a picture of its own. By kozec, with changes by Cláudio Sampaio.

### `sc2.svg`: Steam Controller (2026)
Darker body with lighter grips. D-pad at the top left, two sticks side by side,
and two square pads below them, each turned slightly outwards. White places for
the face buttons, the Steam button and the three small buttons. Triggers above the
bumpers. The four paddles, with their names, and the stick sensors are invisible
until highlighted. By Cláudio Sampaio, traced for this project.

It is generated: change `tools/sc2-source.svg` and run `tools/gen_sc2_image.py`,
which says what it cannot reproduce. The same goes for `button-images/sc2_*.svg`
and part of `images/sc2`.

### `deck.svg`: Steam Deck
The left and right ends of the device, with the screen cut out between two zigzag
lines. On each side a stick and a square pad, the d-pad at the far left, and
speaker slots at the bottom. The four paddles, with their names, and the stick
sensors are invisible until highlighted. By kozec, with changes by Cláudio Sampaio.

### `ds4.svg`: DualShock 4
Two sticks at the bottom centre, a d-pad drawn as a thin outline in a circle, and
an empty circle for the face buttons. Wide dark touchpad with straight edges at the
top. By kozec and tom, with a change by Cláudio Sampaio.

### `ds5.svg`: DualSense
As `ds4`, with longer grips, a touchpad with rounded sides, and a d-pad made of four
separate keys with arrows. By Travis Nickles, based on `ds4`, with a change by
Cláudio Sampaio.

### `psx.svg`: DualShock (PlayStation 1 and 2)
Straight body between two large circles, for the d-pad and the face buttons, and
two sticks in circles that overlap them. By kozec and tom, with a change by Cláudio
Sampaio.

### `ps1.svg`: first PlayStation controller
As `psx`, without sticks. Dark d-pad in four pieces. By kozec, with a change by
Cláudio Sampaio.

### `snes.svg`: Super Nintendo controller
Flat body with round ends. Dark d-pad on the left. On the right, a dark disc with
two light diagonal bars for the face buttons. By kozec and tom, with a change by
Cláudio Sampaio.

### `x360.svg`: Xbox 360 controller
Stick at the top left, with the d-pad to the right below it, and the second stick
to the right of that. By kozec and tom, with a change by Cláudio Sampaio.

### `remotepad.svg`: gamepad on a phone
A phone lying on its side and slightly turned, with a small gamepad on its screen.
The buttons are part of the picture, and nothing in it can be highlighted. By kozec,
with a change by Cláudio Sampaio.

## Other pictures

| Files, in `images/` | What they are | By |
| --- | --- | --- |
| `button-images/*.svg` | images of single buttons, in colour and, with `.bw`, in black and white. `CROSS` to `TRIANGLE` are PlayStation, `1` to `4` numbered, `snes*` Super Nintendo, `ds4*` and `ds5*` the small buttons of those controllers | kozec, tom, Travis Nickles, Cláudio Sampaio |
| `button-images/sc2_*.svg`, `button-images/sc_C.svg` | the buttons of the Steam Controller 2, and the Steam logo for the first one | Cláudio Sampaio |
| `sc/`, `sc2/`, `deck/` | images of single inputs of those controllers, for use beside the picture | Cláudio Sampaio; the paddles in `sc2/` started from kozec's grips |
| `controller-icons/<type>-<0 to 6>.svg` | small controller in one of seven colours, to tell controllers apart | kozec, Martin Rys, Travis Nickles; `sc2-*` by Cláudio Sampaio, with the colours of the older ones |
| `controller-icon.svg`, `controller-icons/unknown.svg` | the same, for no controller and for an unknown one | kozec |
| `binding-display.svg` | background of the display of current bindings, with the first Steam Controller | kozec |
| `binding-display/*.svg` | the same for other controllers, generated from their pictures by `tools/gen_binding_display.py` | Cláudio Sampaio, from the pictures above |
| `A.svg`, `LB.svg`, `STICK.svg`, `HOLD.svg` and others in capitals | small signs used in that display. Some are links into `button-images` | kozec, tom, Daniel Rong |
| `buttons.svg`, `axistrigger.svg` | the Xbox 360 controller that is emulated, to choose a button or an axis on. Their areas are named after the output and not after the input | kozec |
| `keyboard.svg` | the on-screen keyboard | kozec, tom |
| `radial-menu.svg` | parts of the round menu | kozec, tom |
| `inputdisplay.svg`, `inputdisplay-cursor.svg` | on-screen display of what is pressed, and its dot | kozec |
| `menu-cursor.svg`, `test-cursor.svg` | pointer in menus and on the keyboard; dot for the position of a stick or pad | kozec |
| `controller-side.svg` | controller from the side, to explain tilting | kozec |
| `ds4-small.svg` | small DualShock 4, for registering a controller | kozec, tom |
| `sc-controller-cc.svg`, `scc-*.svg`, `16x16/`, `24x24/`, `256x256/` | icons of the application and of the daemon's state | Cláudio Sampaio; `scc-statusicon.svg` by kozec |

## Making a new controller picture

A replacement has to keep what programs look for, all of it described in
[controller-pictures.md](controller-pictures.md):

- the same file name, and a `viewBox` with the same size as `width` and `height`;
- a group with the id `controller` that holds the drawing;
- an `AREA_` rectangle for each input, and the `TEST` rectangles;
- an element with the name of each input, to highlight. Give its `fill` in `style`
  and not as an attribute, because the GTK interface only looks there;
- no images for the face buttons, unless the description file says so.

If a tool that makes SVG files smaller is used, it must not remove ids, invisible
elements or rectangles. `tools/svgo.config.js` has settings that keep them.
