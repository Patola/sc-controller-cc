# Notes for the Qt interface

Mistakes found in the GTK interface that the Qt one must not repeat. These
describe behaviour only, so they can be read by anyone working on the Qt side.

## A control must show what the binding is

**What happened.** A stick was bound to a D-pad. Switching to the "Joystick /
Mouse" page showed "Left Stick" in its pulldown, only because that was the first
entry. The binding was still the D-pad. Choosing "Left Stick" did nothing, since
it was already selected and a pulldown reports only changes. Pressing OK then
saved the D-pad, with no warning. The options below stayed greyed out according
to the D-pad, so they looked broken too. The gyro page did the same with "Mouse
(Desktop)".

**Rules.**

1. If nothing in a list matches the current binding, show nothing as selected,
   with a hint such as "Choose an output". Never fall back to the first entry.
   Qt has the same trap: a `ComboBox` starts at `currentIndex: 0`, so set it to
   `-1`.
2. React to the user picking an entry, not to the index changing. In QML that is
   `onActivated`, not `onCurrentIndexChanged`. `activated` is also sent when the
   entry that is already selected is picked again.

## Showing a binding must not change it

**What happened.** Loading a binding into the page selected the matching entry,
and selecting an entry applied it. The entry is a template, so opening a binding
that differed slightly replaced it: a scroll wheel gained a trackball effect, and
a stick had its Y axis reversed. Pressing OK saved that.

Two more cases with the same cause:

- **Clicking the "DPAD / Menu" page** replaces any other kind of binding with an
  empty D-pad at once, before anything is chosen there.
- **Opening an on-screen keyboard binding** such as "close keyboard" or "press
  key" shows it as "None", and OK then erases it. The page selects the right
  entry and then selects "None" on top of it, and each selection is applied.

**Rules.**

1. Keep the binding in one place and have every control read from it. Only a
   user's action may write to it.
2. Opening an editor, changing page and coming back must leave the binding
   exactly as it was, character for character.
3. A page that needs a choice first must wait for it. Until then the old binding
   stays, and the page says what choosing something will replace.

## A controller's settings must be easy to find

**What happened.** The settings of one controller are in a window of their own:
its name and icon, LED brightness, turning off when idle, pad rotation, which
side messages appear on, and the default menu controls. The only way in is to
right-click the controller's icon beside the profile name and choose "Configure
Controller". Nothing on screen suggests it. The maintainer had never seen that
window, and looked for the LED brightness in the global settings, which have a
"Controllers" page that does not mention it.

**Rules.**

1. Every connected controller has a visible button that opens its settings. A
   context menu may repeat an action, but must never be the only way to it.
2. The global settings lead there too: their page about controllers lists the
   connected ones, and choosing one opens the same settings.
3. Show only what the controller supports. The GTK window offers LED brightness
   for every controller, including those where it does nothing.

## How to test it

The first list is for the two sections about bindings.


For every binding in the profile corpus, and in the on-screen keyboard's own
profile:

- open it, press OK, and compare the saved text with the original;
- visit every page without touching anything, and compare again;
- on every page, pick each entry straight away and check that the binding
  changed, including the entry that comes first.

For the settings of a controller: ask someone who does not know the program to
change the LED brightness, without telling them where it is.
