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
| string | single or double quotes | `'Default.menu'` |
| separator | `,` between arguments | |

Whitespace between tokens is insignificant -- inside parentheses, around
commas, even between a keyword and its opening parenthesis -- and tabs count as
whitespace.

**Leading whitespace before the whole expression is rejected**, while trailing
whitespace is accepted. `   button(KEY_A)` fails to parse and
`button(KEY_A)   ` does not. This is asymmetric and almost certainly
unintentional, but it is the behaviour, and an implementation that quietly
accepts both would disagree with the program that writes these files.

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
    call        = identifier "(" [ arguments ] ")"
    arguments   = expression { "," expression }
    constant    = identifier [ "." identifier ]

An argument may itself be a complete expression, so actions nest. The deepest
nesting in the corpus is six levels and the longest single action string is 595
characters.


Operators, and the trap in them
-------------------------------

- `and` combines actions to run **at the same time**.
- `;` combines actions to run **in sequence**.
- A newline means the same thing as `and`.

**Neither operator binds tighter than the other, and both are
right-associative.** The first operator encountered becomes the outermost node
and everything after it is parsed as one expression. This is not what most
languages do and it is the thing an independent implementation is most likely
to get wrong:

    button(KEY_A) and button(KEY_B) ; button(KEY_C)

        MultiAction
          button(KEY_A)
          Macro
            button(KEY_B)
            button(KEY_C)

    button(KEY_A) ; button(KEY_B) and button(KEY_C)

        Macro
          button(KEY_A)
          MultiAction
            button(KEY_B)
            button(KEY_C)

If `and` bound tighter, the first example would group `A and B` together and
run that sequence against `C`. It does not.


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

- **Root keys not in [profile-file.md](profile-file.md)**: `_`, `cpad`, `dpad`,
  `rstick` and `is_template` all appear in real profiles. `dpad` and `rstick`
  occur in 103 of 346, from controllers with those inputs.
- **`XY` is undocumented** in [actions.md](actions.md) but is used 265 times in
  the corpus. `None` and `relXY` are also registered and undocumented, but
  unused.
- **Profiles are strict JSON.** Four profiles in a real configuration contain
  trailing commas and are rejected by Python's `json` module, so the
  application cannot load them at all. Whatever wrote them was not this
  program's saver.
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
