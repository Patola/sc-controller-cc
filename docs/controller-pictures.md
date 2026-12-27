Controller pictures: areas and highlights
-----------------------------------------

An interface shows a picture of the controller, lets the user click an input on
it, and colours inputs that are pointed at or pressed. This document describes
how the pictures support that. [picture-catalogue.md](picture-catalogue.md)
lists the pictures, and
[controller-description-files.md](controller-description-files.md) says which
one belongs to which controller.

The pictures are SVG files in `images/controller-images`, inside the directory
that the daemon gives in [`Shared data:`](protocol.md#shared-data-path).

## Areas

An area is an invisible `rect` whose `id` starts with `AREA_`. What follows, up to
the next underscore, says which input is there:

- `AREA_A` is the A button.
- `AREA_LPAD_1`, `AREA_LPAD_2` and so on are parts of one area, for the left
  pad. The end only makes the id unique, and is not always a plain number.
  Together, the rectangles follow a round shape.
- `AREA_LPADTEST`, and others that end in `TEST`, are not for clicking. See
  [Showing a position](#showing-a-position).

`x`, `y`, `width` and `height` are in the coordinates of the rectangle's parent.
Every `transform` of the rectangle and its parents applies, and one picture
(`snes`) has mirrored groups, so take the whole transform and not only the
offset. The result is in the coordinates of the `viewBox`, whose origin is not
always 0: `sc2` starts at y = -36.

Areas can overlap. On the picture of the Steam Deck, the lowest part of the left
pad's area covers about half of the Steam button. **When several areas contain the
point, choose the smallest rectangle.**

### What an area stands for

| Area | Input | In the profile |
| --- | --- | --- |
| `A`, `B`, `X`, `Y`, `BACK`, `C`, `START`, `DOTS`, `LB`, `RB`, `LGRIPTOUCH`, `RGRIPTOUCH` | the button or sensor of that name | `buttons`, under the same name |
| `LT`, `RT` | trigger | `trigger_left`, `trigger_right` |
| `STICK` | left stick | `stick` |
| `RSTICK` | right stick, on controllers that also have a right pad | `rstick` |
| `LPAD` | left pad; the d-pad on controllers without a left pad | `pad_left` |
| `RPAD` | right pad; the right stick on controllers without a right pad | `pad_right` |
| `CPAD` | touchpad in the centre | `cpad` |
| `DPAD` | d-pad, on controllers that also have a left pad | `dpad` |

Pressing a stick or a pad is an input of its own, with no area: `STICKPRESS`,
`RSTICKPRESS`, `LPAD`, `RPAD` and `CPADPRESS` in `buttons`. The same goes for the
stick touch sensors `LSTICKTOUCH` and `RSTICKTOUCH`, and for the grips. An
interface has to offer these in another way, for example beside the picture.

On `ps1` and `snes`, which have a d-pad and no stick, the d-pad is `STICK`.

`snes` names its triggers `LTRIG` and `RTRIG`. They mean `LT` and `RT`.

### Areas in each picture

| Picture | Areas, besides `A B X Y BACK START C LT RT` |
| --- | --- |
| `sc` | `LB RB STICK LPAD RPAD` |
| `sc2` | `LB RB STICK RSTICK LPAD RPAD DPAD DOTS LGRIPTOUCH RGRIPTOUCH` |
| `deck` | `LB RB STICK RSTICK LPAD RPAD DPAD DOTS` |
| `ds4`, `ds5` | `LB RB STICK LPAD RPAD CPAD` |
| `psx`, `remotepad`, `x360` | `LB RB STICK LPAD RPAD` |
| `ps1` | `LB RB STICK` |
| `snes` | `STICK` |

## Button images

The pictures do not contain the images of the buttons `A`, `B`, `X`, `Y`,
`BACK`, `C`, `START` and `DOTS`, because the same picture is used with different
ones. The interface adds them; the description file says which.

An image is `images/button-images/<name>.svg`. What to draw is the group with
the id `button`:

1. Take the contents of that group. Ignore any `transform` on the group itself
   and on its parents.
2. Put the origin of the contents at the top left corner of the button's area.
3. If the area's rectangle has the attribute `scc-button-scale`, scale the
   contents by it. With `w` the width of the area and `s` the scale, move the
   image by `(w - w*s) / 2` to the right if `s` is below 1, which centres it, and
   by `(w*s - w) / 4` to the left if it is above 1. The same for the height, up
   and down.

In the picture, draw them inside the group with the id `controller`, after its
other contents. Give each the id of its button, so that it can be highlighted.

## Highlights

To highlight an input, change the colour of the element whose `id` is the name
of the input. The names are those of the areas and of the buttons, so
`STICKPRESS`, `LGRIP` or `LSTICKTOUCH` can be highlighted even though they have
no area.

- For a shape, set `fill` to the colour, and `opacity` and `fill-opacity` to 1.
  Some elements are fully transparent until then: the paddles and the stick touch
  sensors in `sc2` and `deck`, and the grips in `sc` and `snes`.
- For a group, do that to every shape and `text` in it that has a `fill` in its
  `style`, even `fill:none`. Leave `tspan` elements alone: they hold the labels of
  the paddles, which then stay dark and readable.
- If there is no such element, there is nothing to highlight. `remotepad` has
  none at all. This is not an error.
- If two elements have the same id, use the first. This happens once, in `snes`.

The GTK interface uses green (`#00FF00`) for the input under the pointer and
light blue (`#60A0FF`) for inputs that are pressed.

## Showing a position

`Event:` messages give the position of sticks and pads (see
[protocol.md](protocol.md#names-of-inputs)). The interface can show it as a dot
that moves inside a rectangle:

| Source in `Event:` | Rectangle |
| --- | --- |
| `STICK` | `AREA_STICKTEST` |
| `RSTICK` | `AREA_RSTICKTEST` |
| `LEFT` | `AREA_LPADTEST` |
| `RIGHT` | `AREA_RPADTEST` |
| `DPAD` | `AREA_DPADTEST` |
| `CPAD` | `AREA_CPAD` |

The middle of the rectangle is position 0 0 and its edges are the ends of the
range. The positive y direction of an event is up, and in the picture it is
down. Hide the dot when both values are 0. If the picture has no such rectangle,
show nothing.
