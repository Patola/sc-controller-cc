# sccprofile

A Python library that reads, edits and writes SC Controller profiles, menus and
action expressions. It needs Python 3.11 or later and nothing else.

It is meant for programs that edit profiles, such as the planned Qt6 interface
([#28](https://github.com/Patola/sc-controller-cc/issues/28)). It does not run
actions or talk to controllers; that is the daemon's job.

## Profiles

```python
>>> from sccprofile import Profile, parse_action
>>> profile = Profile.load("default_profiles/Desktop.sccprofile")
>>> profile.button("A").action_text
'button(Keys.KEY_ENTER)'
>>> profile.inputs["stick"].action.keyword
'dpad'

```

Change a binding and save it:

```python
>>> binding = profile.button("A")
>>> _ = binding.set_action_text("button(Keys.KEY_SPACE)")
>>> binding.name = "Jump"
>>> profile.save("/tmp/example.sccprofile")

```

`buttons` and `inputs` use the names found in the file. `button()` also finds a
button by its other name, such as `STICK` for `STICKPRESS`. `load_menu` and
`save_menu` do the same job for menu files.

## Actions

An action is a tree of read-only nodes. To edit one, build a new node with
`replace`:

```python
>>> from sccprofile import Number, to_string
>>> action = parse_action("mode(RT >= 0.7, mouse(ROLL), None)")
>>> threshold = action.args[0]
>>> action = action.replace(args=(threshold.replace(value=Number(0.5)), *action.args[1:]))
>>> to_string(action)
'mode(RT >= 0.5, mouse(ROLL), None)'

```

`multi` joins actions that run together, and `macro` joins steps that run in
order:

```python
>>> from sccprofile import macro, multi
>>> a, b, c = (parse_action(f"button(KEY_{k})") for k in "ABC")
>>> to_string(macro(multi(a, b), c))
'button(KEY_A) and button(KEY_B); button(KEY_C)'

```

`parse_action` never fails. To report mistakes while someone is typing, use
`parse_action_strict`, which raises `ParseError` with the position.

## What an action takes

`KEYWORDS` says what arguments each keyword takes, for building a form:

```python
>>> from sccprofile import KEYWORDS
>>> [signature] = KEYWORDS["feedback"].signatures
>>> str(signature)
'(side [, amplitude [, frequency [, period [, count]]]], action)'
>>> side, amplitude = signature.params[:2]
>>> side.choices()
['LEFT', 'RIGHT', 'BOTH']
>>> amplitude.default, amplitude.minimum, amplitude.maximum
('512', 1, 32767)

```

`signature.items` keeps the optional and repeated groups. Only `osd` has more
than one signature. To fill a form from an existing action, `match_call` tells
which parameter each argument is:

```python
>>> from sccprofile import match_call
>>> [p.name for p in match_call(parse_action("osd(5, 'Hello')")).params]
['timeout', 'text']

```

`check_action` lists what is wrong with an action. Nothing calls it for you, and
saving never depends on it:

```python
>>> from sccprofile import check_action
>>> for problem in check_action(parse_action("mode(RT, button(LEFT))")):
...     print(problem.level.value, "-", problem.message)
undocumented - button: 'RT' is not documented here
invalid - button1: expected a key or button, not 'LEFT'

```

*Undocumented* means that real profiles do this and no document mentions it. Do
not show it to a user as a mistake.

## Names

`OFFERED_INPUTS` holds the keys, buttons and axes to put in a menu, by group.
`CONTROLLER_BUTTONS`, `TOUCH_SENSORS`, `TRIGGERS` and `CONTROLLER_INPUTS` hold
the controller's own, with a label for each.

```python
>>> from sccprofile import INPUT_NAMES, OFFERED_INPUTS, TOUCH_SENSORS
>>> list(OFFERED_INPUTS)
['Keyboard', 'Mouse buttons', 'Gamepad buttons', 'Gamepad axes', 'Mouse axes']
>>> [n.text for n in OFFERED_INPUTS["Mouse axes"]]
['Rels.REL_X', 'Rels.REL_Y', 'Rels.REL_WHEEL', 'Rels.REL_HWHEEL']
>>> TOUCH_SENSORS["LPADTOUCH"]
'Left pad, touched'

```

The gamepad groups do nothing while "Emulate a Gamepad" is off.

`INPUT_NAMES` holds every name the Linux kernel defines. All are valid, so if a
profile uses one that is not on offer, show it and leave it alone. It may be
another name for one that is:

```python
>>> from sccprofile import input_name_for_code
>>> input_name_for_code("Keys", INPUT_NAMES["BTN_SOUTH"].code).name
'BTN_A'

```

The kernel's names are in `_input_codes.py`. To update it from the
kernel headers on your machine:

```bash
python3 -m sccprofile.generate_input_codes
```

## What it does not understand, it keeps

- An action it cannot read becomes an `Opaque` node holding the exact text. Show
  it as text, not as a form.
- An action nobody edited is saved exactly as it was written.
- Unknown JSON keys, and values of an unexpected type, are saved again unchanged.

An `Opaque` node can always be saved as a whole action. Inside another action it
could change meaning, so unless it is a single call to an unknown keyword,
writing it raises `SerializationError`. Check `can_be_nested` first:

```python
>>> parse_action("OSK.close(); OSK.move()").can_be_nested
False
>>> parse_action("futureaction(42)").can_be_nested
True

```

## What it does not do

- Refuse an action with wrong arguments: `button(1, 'x')` is read and saved like
  any other. Use `check_action` to find out.
- Convert profiles written by older versions. It only reports the version.
- Treat equivalent forms as one, such as `X` and `Y` keys and an `XY(...)` action.
- Read calls such as `OSK.close()`, or comparisons other than `>=`. Both are kept
  as `Opaque` text.

## Checking it against real profiles

```bash
python3 -m sccprofile.roundtrip default_profiles profile_examples ~/.config/scc-cc/profiles
```

This only reads the files. It reports how many actions were understood, and
exits with an error if saving a file would lose data or alter an action. The
layout of the JSON may still change the first time a file is saved.

To compare the same files with the signatures:

```bash
python3 -m sccprofile.check_corpus default_profiles profile_examples ~/.config/scc-cc/profiles
```

## Licence and contributing

This directory is under the [MIT licence](LICENSE). The rest of the repository
is GPL-2.0-only.

To keep that separation, the library is written without reference to the GPL
code. **Do not read or copy from `scc_cc/` when changing it.** Work from the
format documents in [docs](../docs) and from profile files, do not copy wording
from those documents, and ask when something is not specified.
