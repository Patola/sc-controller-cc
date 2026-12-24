"""The action expression grammar, as docs/action-grammar.md specifies it.

These pin behaviour that was quietly wrong until recently, so that it cannot
drift back: the two operators had equal precedence, leading whitespace was a
syntax error while trailing whitespace was not, and an empty action raised
IndexError out of the loader instead of being reported as unparseable.
"""
import pytest

from scc_cc.gui.parser import GuiActionParser
from scc_cc.parser import ParseError


def parse(expression):
	return GuiActionParser().restart(expression).parse()


def rejected(expression):
	return type(parse(expression)).__name__ == "InvalidAction"


def shape(action):
	"""(type name, [children]) -- enough to pin a parse tree."""
	children = getattr(action, "actions", None) or []
	return (type(action).__name__, [shape(c) for c in children])


def test_semicolon_binds_looser_than_and():
	"""'a and b ; c' runs a and b together, then c."""
	kind, kids = shape(parse("button(KEY_A) and button(KEY_B) ; button(KEY_C)"))
	assert kind == "Macro"
	assert [k for k, _ in kids] == ["MultiAction", "ButtonAction"]


def test_and_after_a_semicolon_groups_on_the_right():
	kind, kids = shape(parse("button(KEY_A) ; button(KEY_B) and button(KEY_C)"))
	assert kind == "Macro"
	assert [k for k, _ in kids] == ["ButtonAction", "MultiAction"]


@pytest.mark.parametrize(("expression", "expected"), [
	("button(KEY_A) and button(KEY_B) and button(KEY_C)", "MultiAction"),
	("button(KEY_A) ; button(KEY_B) ; button(KEY_C)", "Macro"),
])
def test_a_run_of_one_operator_is_flat(expression, expected):
	"""Three actions joined by one operator are three children of one node,
	not a nest of pairs."""
	kind, kids = shape(parse(expression))
	assert kind == expected
	assert len(kids) == 3


def test_a_newline_joins_like_and():
	assert shape(parse("button(KEY_A)\nbutton(KEY_B)"))[0] == "MultiAction"


@pytest.mark.parametrize("expression", [
	"   button(KEY_A)",
	"\tbutton(KEY_A)",
	"\nbutton(KEY_A)",
	"\r\n\n  button(KEY_A)",
	"button(KEY_A)   ",
	"button(KEY_A)\n",
])
def test_whitespace_around_an_expression_is_insignificant(expression):
	"""Leading whitespace used to be a syntax error while trailing was fine."""
	assert shape(parse(expression)) == shape(parse("button(KEY_A)"))


@pytest.mark.parametrize("expression", [
	"button(KEY_A) and",
	"button(KEY_A);",
	"button(KEY_A)\n",
])
def test_a_dangling_operator_is_tolerated(expression):
	"""';' and a newline were already tolerated here; 'and' was not."""
	assert not rejected(expression)


@pytest.mark.parametrize("expression", ["", "   ", "\n"])
def test_an_empty_action_is_reported_not_raised(expression):
	"""This used to raise IndexError straight out of Profile.load."""
	assert rejected(expression)
	with pytest.raises(ParseError):
		from scc_cc.parser import ActionParser
		ActionParser().restart(expression).parse()


@pytest.mark.parametrize("expression", [
	"button(KEY_A) junk",
	"button(KEY_A",
	"button(KEY_A))",
	"and button(KEY_A)",
	"BUTTON(KEY_A)",
])
def test_malformed_input_is_still_rejected(expression):
	"""Being forgiving about whitespace must not mean accepting nonsense."""
	assert rejected(expression)


def test_exponent_notation_survives_a_round_trip():
	"""The serialiser writes small floats as 1e-05, so the parser has to read
	them back. Rejecting exponents would make the program unable to read what
	it writes."""
	action = parse("sens(0.00001)")
	assert not rejected(action.to_string())


# -- issue #29: a backslash in a quoted string doubled on every save --------

@pytest.mark.parametrize("expression", [
	r"name('Mel\xe9e', button(Keys.KEY_V))",
	r"name('C:\path', button(Keys.KEY_V))",
	r"name('quote\'s', button(Keys.KEY_V))",
	"name('plain', button(Keys.KEY_V))",
	r"menu('with\\backslash.menu')",
])
def test_a_quoted_string_survives_repeated_saves(expression):
	"""Reading stripped the quotes and took the rest literally while writing
	escaped with repr(), so the two were not inverses and every backslash
	gained another on each cycle."""
	once = parse(expression).to_string()
	twice = parse(once).to_string()
	assert once == twice, "grew from %r to %r" % (once, twice)


def test_an_escape_is_read_as_the_character_it_names():
	"""'Mel\\xe9e' was written by a version that escaped non-ASCII, and means
	Melée. Reading it as nine literal characters is what started the drift."""
	from scc_cc.tools import unquote
	assert unquote(r"'Mel\xe9e'") == "Mel\xe9e"


def test_an_invalid_escape_is_kept_as_written():
	"""A name is not a Python literal. 'C:\\path' has no valid escape in it and
	must survive rather than raise."""
	from scc_cc.tools import unquote
	assert unquote(r"'C:\path'") == "C:\\path"


def test_quote_and_unquote_are_inverses():
	from scc_cc.tools import quote, unquote
	for value in ("plain", "Mel\xe9e", "C:\\path", "it's", 'say "hi"', "both ' and \""):
		assert unquote(quote(value)) == value, value
