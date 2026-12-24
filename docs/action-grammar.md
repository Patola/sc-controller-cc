SC Controller action expression grammar
=======================================

The value of an `"action"` key in a profile is a string in a small expression
language. [profile-file.md](profile-file.md) specifies the JSON around it and
[actions.md](actions.md) lists what each action does; neither states the syntax
of the string itself, which is what this document is for.

It exists so that the language can be implemented **independently of the
implementation in `scc_cc`** -- see issue #28. Everything below was established
from the existing documentation, from a corpus of 346 profile files, and by
probing the parser's observable behaviour. Where this document and the code
disagree, the code is right and this document is a bug.


Lexical elements
----------------

| element | form | example |
| --- | --- | --- |
| identifier | letter or `_`, then letters, digits or `_` | `button`, `KEY_A` |
| dotted constant | identifier, `.`, identifier | `Keys.KEY_ENTER`, `Axes.ABS_X` |
| integer | optional `-`, then digits | `42`, `-1` |
| float | optional `-`, digits, `.`, digits | `0.5`, `-1.25` |
| string | single or double quotes, with the usual escapes | `'Default.menu'`, `'it\'s'` |
| separator | `,` between arguments | |
| comparison | `>=`, only [in `mode`](#comparisons) | `RT >= 0.7` |

Whitespace between tokens is insignificant -- inside parentheses, around
commas, even between a keyword and its opening parenthesis -- and tabs count as
whitespace.

Whitespace before and after the whole expression is accepted, and so is a
newline in either position. Until recently leading whitespace was a syntax
error while trailing whitespace was fine; that asymmetry was an accident of
building on Python's tokeniser and has been removed.

An argument list may be empty: `clearosd()` is valid and 334 zero-argument
calls appear in the corpus.

Single quotes are overwhelmingly the convention; double quotes parse and occur
in three places in the corpus. An implementation must read both and should
write single quotes, so that output matches what the existing tools produce.


Grammar
-------

    expression  = sequence
    sequence    = term [ operator sequence ]
    operator    = "and" | ";" | newline
    term        = call | constant | number | string
    call        = [ identifier "." ] identifier "(" [ arguments ] ")"
    arguments   = argument { "," argument }
    argument    = expression | comparison
    comparison  = identifier ">=" number
    constant    = identifier [ "." identifier ]

An argument may itself be a complete expression, so actions nest. The deepest
nesting in the corpus is six levels and the longest single action string is 595
characters.


<a name="comparisons"></a>Comparisons
-------------------------------------

An argument of `mode` that would name a button may instead compare a trigger
with a number:

    mode(RT >= 0.7, gyroabs(Axes.ABS_Z, Axes.ABS_RZ), None)

The number is a fraction of the trigger's full travel, so this enables the
gyroscope while the right trigger is pressed at least 70% of the way.

Nine action strings in the corpus use this, always as `LT` or `RT`, then `>=`,
then a float. Whether other inputs, operators or kinds of number are accepted is not
specified here; an implementation should preserve them as it does any
construct it does not recognise.


Dotted calls
------------

The on-screen keyboard's own profile, `.scc-osd.keyboard.sccprofile`, calls
actions through a dotted name: `OSK.cursor(LEFT)`, `OSK.press(RIGHT)`,
`OSK.move()` and `OSK.close()`. They appear in no other profile, and what
each one does is not documented. No other namespace is known to be callable.


Operators, and the trap in them
-------------------------------

- `and` combines actions to run **at the same time**.
- `;` combines actions to run **in sequence**.
- A newline means the same thing as `and`.

**`;` binds looser than `and`**, as the words suggest: a sequence of things,
each of which may be several actions at once. Both associate left to right,
and a run of the same operator produces one flat node rather than a nest.

    button(KEY_A) and button(KEY_B) ; button(KEY_C)

        Macro
          MultiAction
            button(KEY_A)
            button(KEY_B)
          button(KEY_C)

    button(KEY_A) and button(KEY_B) and button(KEY_C)

        MultiAction
          button(KEY_A)
          button(KEY_B)
          button(KEY_C)

Older versions gave the two operators equal precedence and made whichever came
first the outermost node, so the first example meant "A, together with the
sequence B then C". Exactly one action string in a corpus of 6,026 mixed the
two operators at all, and in that one they sat in separate nested arguments
where precedence never applied, so nothing in practice changed meaning.

A dangling operator at the end of an expression -- `and`, `;` or a newline --
is tolerated and ignored.


A quoted string is read with the escape sequences a Python string literal
would use, and written the same way, so the two are inverses and a value
survives any number of saves. A backslash that begins no valid escape, as in
`'C:\path'`, is kept as written rather than rejected.


Constructs the reader does not recognise
----------------------------------------

**An expression that cannot be parsed must be preserved exactly, not
discarded.** A profile may legitimately contain actions newer than the program
reading it, and an editor that drops what it does not understand destroys the
user's configuration silently.

The existing GTK interface gets this right and an independent implementation
must do the same: a parse failure becomes an opaque node that holds the
original text, renders as text rather than as a form, and serialises back
byte-identically. Confirmed by round-tripping a profile containing
`futureaction(42)` through load and save -- it comes back untouched.

This applies to unknown keywords, not to malformed syntax, though treating both
the same way is safe and simpler.


Gaps in the existing documentation
----------------------------------

Found while writing this, listed so they can be fixed rather than forgotten:

- ~~Root keys not in profile-file.md~~ and ~~`XY` is undocumented~~: both
  fixed. `_`, `cpad`, `dpad`, `rstick` and `is_template` are described in
  [profile-file.md](profile-file.md), the profile version there is corrected
  from 1 to the 1.4 the program actually writes, and `XY` has an entry in
  [actions.md](actions.md).
- ~~Comparisons in `mode`~~ and ~~dotted calls~~: both described above.
- ~~`None` and `relXY`~~: `relXY` has an entry in [actions.md](actions.md), and
  appears nowhere in the corpus. `None` appears 50 times, mostly in place of an
  action, where it does nothing. It also appears as an axis in `gyroabs` and in
  `mouse(None, 1.0)`, which is not described anywhere.
- **Profiles are strict JSON.** Four profiles in a real configuration contained
  trailing commas and could not be loaded at all. They were repaired by hand;
  whatever wrote them was not this program's saver.
- ~~A backslash in a quoted string gains another on every save.~~ Fixed; see
  issue #29. Reading and writing a quoted value are now inverses, so a string
  survives any number of saves. A name stored as `'Mel\xe9e'` by an older
  version is read as `Melée`, which is what it meant.
- 32 registered keywords appear nowhere in the corpus. They are valid; they
  simply have no real-world example to check an implementation against.


Evidence
--------

From 346 profiles containing 5,915 action strings:

| | count |
| --- | --- |
| distinct keywords used | 42 |
| registered in code | 74 |
| documented in actions.md | 76 |
| used but unregistered | 0 |
| dotted constants | 5,862 |
| single-quoted strings | 1,495 |
| `and` | 138 |
| `;` | 6 |
| newline as operator | 0 |
| zero-argument calls | 334 |

That `;` appears six times and the newline form never does is worth knowing
before spending effort on either.
