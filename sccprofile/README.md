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

- Check arguments: `button(1, 'x')` is accepted. The
  [action reference](../docs/actions.md) describes what each keyword takes.
- List the valid keys, axes and buttons.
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

## Licence and contributing

This directory is under the [MIT licence](LICENSE). The rest of the repository
is GPL-2.0-only.

To keep that separation, the library is written without reference to the GPL
code. **Do not read or copy from `scc_cc/` when changing it.** Work from the
format documents in [docs](../docs) and from profile files, do not copy wording
from those documents, and ask when something is not specified.
