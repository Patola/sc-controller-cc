# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Read, represent, edit and write SC Controller profiles and action expressions.

A standalone library for the Qt6 interface (issue #28). It parses, represents
and writes; it does not execute actions and does not touch hardware, because
running an action is the daemon's job.

	>>> from sccprofile import parse_action, to_string
	>>> action = parse_action("button(Keys.KEY_A) and button(Keys.KEY_B)")
	>>> [a.keyword for a in action.actions]
	['button', 'button']
	>>> to_string(action)
	'button(Keys.KEY_A) and button(Keys.KEY_B)'

	>>> from sccprofile import Profile
	>>> profile = Profile.load("default_profiles/Desktop.sccprofile")  # doctest: +SKIP
	>>> profile.inputs["stick"].action.keyword                         # doctest: +SKIP
	'dpad'

**Licence, and why this package exists at all.** This package is under the MIT
licence; see `LICENSE` beside this file. The rest of sc-controller-cc is
GPL-2.0-only. Qt's Python bindings are LGPL-3.0 (PySide6) or GPL-3.0
(PyQt6), and neither can be linked into GPL-2.0-only code, so the Qt
interface has to be a genuinely separate program: it talks to the daemon over
the socket protocol and imports nothing from `scc_cc`. A GUI still has to
read, edit and write profile files, which is what this package is for.

It is therefore a clean-room implementation: every module here was written
from the specifications in `docs/` -- `action-grammar.md`, `profile-file.md`,
`actions.md` and `menu-file.md` -- and from profile files as data, with no
reference to the implementation in `scc_cc`. Nothing in this package imports
`scc_cc`, and `tests/test_sccprofile_files.py` checks that it stays
that way.
"""

from .binding import Binding, Ring
from .errors import (
	LexError,
	ParseError,
	ProfileError,
	SCCProfileError,
	SerializationError,
)
from .jsonio import dumps_json
from .lexer import Token, TokenKind, tokenize
from .menu import (
	Generator,
	MenuEntry,
	MenuItem,
	Separator,
	Submenu,
	dumps_menu,
	load_menu,
	loads_menu,
	menu_from_json,
	menu_to_json,
	save_menu,
)
from .nodes import (
	AtLeast,
	Call,
	Constant,
	Macro,
	MultiAction,
	Node,
	Number,
	Opaque,
	String,
	macro,
	multi,
)
from .parser import Parser, parse_action, parse_action_strict
from .profile import BUTTON_ALIASES, CURRENT_VERSION, INPUT_KEYS, Profile
from .registry import KEYWORDS, Category, Keyword, is_known_keyword, keywords_by_category
from .strings import decode_escapes, encode_string
from .writer import to_string

__all__ = [
	"BUTTON_ALIASES",
	"CURRENT_VERSION",
	"INPUT_KEYS",
	"KEYWORDS",
	"AtLeast",
	"Binding",
	"Call",
	"Category",
	"Constant",
	"Generator",
	"Keyword",
	"LexError",
	"Macro",
	"MenuEntry",
	"MenuItem",
	"MultiAction",
	"Node",
	"Number",
	"Opaque",
	"ParseError",
	"Parser",
	"Profile",
	"ProfileError",
	"Ring",
	"SCCProfileError",
	"Separator",
	"SerializationError",
	"String",
	"Submenu",
	"Token",
	"TokenKind",
	"decode_escapes",
	"dumps_json",
	"dumps_menu",
	"encode_string",
	"is_known_keyword",
	"keywords_by_category",
	"load_menu",
	"loads_menu",
	"macro",
	"menu_from_json",
	"menu_to_json",
	"multi",
	"parse_action",
	"parse_action_strict",
	"save_menu",
	"to_string",
	"tokenize",
]
