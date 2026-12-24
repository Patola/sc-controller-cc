# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""sccprofile: the action expression language, against docs/action-grammar.md.

Clean-room: written from the documents in docs/, not from scc_cc or its tests.
"""
import random

import pytest

from sccprofile import (
	AtLeast,
	Call,
	Constant,
	Macro,
	MultiAction,
	Number,
	Opaque,
	ParseError,
	SerializationError,
	String,
	decode_escapes,
	encode_string,
	macro,
	multi,
	parse_action,
	parse_action_strict,
	to_string,
)

A, B, C = (Call("button", (Constant(f"KEY_{k}"),)) for k in "ABC")
a, b, c = "button(KEY_A)", "button(KEY_B)", "button(KEY_C)"


@pytest.mark.parametrize(("text", "tree"), [
	("clearosd()", Call("clearosd")),
	("LEFT", Constant("LEFT")),
	("button(Keys.KEY_A)", Call("button", (Constant("KEY_A", "Keys"),))),
	("sens(-1, 0.5, -1.25)", Call("sens", (Number(-1), Number(0.5), Number(-1.25)))),
	("profile('it\\'s')", Call("profile", (String("it's"),))),
	('profile("it\'s")', Call("profile", (String("it's"),))),
	(" \t\n button\t( KEY_A\n) \n", A),
	(f"{a} and {b} and {c}", MultiAction((A, B, C))),
	(f"{a}; {b}; {c}", Macro((A, B, C))),
	(f"{a}\n{b}", MultiAction((A, B))),
	(f"{a}\nand\n\t{b}", MultiAction((A, B))),
	# ';' binds looser than 'and', on either side
	(f"{a} and {b} ; {c}", Macro((MultiAction((A, B)), C))),
	(f"{a} ; {b} and {c}", Macro((A, MultiAction((B, C))))),
	(f"repeat({a}; {b})", Call("repeat", (Macro((A, B)),))),
	("mode(RT>=0.7, clearosd(), None)", Call("mode", (
		AtLeast(Constant("RT"), Number(0.7)), Call("clearosd"), Constant("None"),
	))),
	# dangling operators
	(f"{a} and", A), (f"{a};", A), (f"{a}\n", A), (f"repeat({a} and)", Call("repeat", (A,))),
])
def test_parse(text, tree):
	assert parse_action_strict(text) == tree


@pytest.mark.parametrize("text", [
	"", "button(", "button(KEY_A,)", "button(KEY_A))", "button(KEY_A) button(KEY_B)", "'open",
	"and", "a ;; b", "a and and b", "a and ; b", "sens(1., mouse())", "led(1e5)", "led(- 1)",
	"OSK.close()", "mode(RT > 0.7, mouse())", "mode(RT <= 0.7, mouse())",
	"mode(RT >= LT, mouse())", "mode(RT >= 0.7 and A, mouse())", "button(RT >= 0.7)", "RT >= 0.7",
])
def test_unreadable_syntax_is_kept_exactly(text):
	with pytest.raises(ParseError):
		parse_action_strict(text)
	tree = parse_action(text)
	assert isinstance(tree, Opaque)
	assert tree.reason
	assert to_string(tree) == to_string(tree, prefer_source=True) == text


def test_unknown_keyword_is_kept_exactly_and_its_siblings_stay_editable():
	tree = parse_action("mode(LGRIP, futureaction( 42,'x' ), button(KEY_A))")
	assert isinstance(tree, Call)
	assert tree.args[1] == Opaque("futureaction( 42,'x' )")
	edited = tree.replace(args=(*tree.args[:2], B))
	assert to_string(edited) == "mode(LGRIP, futureaction( 42,'x' ), button(KEY_B))"


@pytest.mark.parametrize("text", ["led(" + "9" * 5000 + ")", "led(" + "9" * 400 + ".0)", "click(" * 5000 + ")" * 5000])
def test_parse_action_never_raises(text):
	assert parse_action(text) == Opaque(text)


def test_editing_keeps_the_spelling_of_what_was_not_edited():
	tree = parse_action("osd(3.0,2,'hi'); profile( 'X' )")
	edited = tree.replace(actions=(tree.actions[0], Call("profile", (String("Y"),))))
	assert to_string(edited, prefer_source=True) == "osd(3.0,2,'hi'); profile('Y')"
	assert to_string(edited) == "osd(3.0, 2, 'hi'); profile('Y')"


@pytest.mark.parametrize("dangling", [" and", ";", "\n", " and\n", "\n and", " ;\n\n"])
def test_dangling_operator_does_not_follow_a_node_to_a_new_place(dangling):
	together, steps = f"{a}  and  {b}", f"{a}  ;  {b}"
	assert to_string(parse_action_strict(together + dangling), prefer_source=True) == together
	assert to_string(parse_action_strict(steps + dangling), prefer_source=True) == steps
	for tree in (
		macro(parse_action_strict(together + dangling), C),
		Macro((parse_action_strict(steps + dangling), C)),
		Call("repeat", (parse_action_strict(steps + dangling),)),
	):
		text = to_string(tree, prefer_source=True)
		assert to_string(parse_action_strict(text)) == to_string(tree)
	# Inside a call that was not edited, the user's spelling stays.
	call = f"repeat({steps};)"
	assert to_string(macro(parse_action_strict(call), C), prefer_source=True) == f"{call}; {c}"


def test_comparison_is_written_with_spaces_and_can_be_edited():
	tree = parse_action("mode(RT>=0.7, clearosd())")
	assert to_string(tree) == "mode(RT >= 0.7, clearosd())"
	edited = tree.replace(args=(tree.args[0].replace(value=Number(0.5)), *tree.args[1:]))
	assert to_string(edited, prefer_source=True) == "mode(RT >= 0.5, clearosd())"


def test_macro_inside_and_has_no_written_form():
	with pytest.raises(SerializationError):
		to_string(MultiAction((A, Macro((B, C)))))


UNSAFE = [
	"OSK.close(); OSK.move()", "OSK.move(), 1", "OSK.close()", "OSK.close() and", "", "button(", "a) and (b",
	"futureaction(1); OSK.move()", "futureaction(1", "'open", "click(" * 5000 + ")" * 5000,
]


@pytest.mark.parametrize("prefer_source", [False, True])
@pytest.mark.parametrize("text", UNSAFE)
def test_unreadable_text_is_written_alone_but_never_inside_another_action(text, prefer_source):
	node = parse_action(text)
	assert isinstance(node, Opaque)
	assert not node.can_be_nested
	assert to_string(node, prefer_source) == text
	assert to_string(multi(node), prefer_source) == to_string(macro(node), prefer_source) == text
	for tree in (
		multi(node, A), multi(A, node), macro(node, A), macro(A, node), macro(multi(A, node), B),
		Call("mode", (Constant("LGRIP"), node, A)), Call("futureaction", (node,)),
		Call("click", (Call("mode", (Constant("LGRIP"), node)),)),
		AtLeast(node, Number(0.5)), AtLeast(Constant("RT"), node),
		parse_action("mode( LGRIP, clearosd() )").replace(args=(Constant("LGRIP"), node)),
	):
		with pytest.raises(SerializationError):
			to_string(tree, prefer_source)


@pytest.mark.parametrize("prefer_source", [False, True])
def test_unknown_call_can_be_put_inside_another_action(prefer_source):
	text = "futureaction( 42,\n'a; b' )"
	node = parse_action(f"  {text} ")
	assert node == Opaque(text)
	assert node.can_be_nested
	for tree, written in (
		(multi(node, A), f"{text} and {a}"),
		(macro(A, node), f"{a}; {text}"),
		(Call("mode", (Constant("LGRIP"), node, A)), f"mode(LGRIP, {text}, {a})"),
	):
		assert to_string(tree, prefer_source) == written
		assert parse_action_strict(written) == tree


@pytest.mark.parametrize("prefer_source", [False, True])
def test_opaque_nodes_built_by_hand_are_checked_by_the_text_that_is_written(prefer_source):
	for text in ("futureaction(1);", " futureaction(1)", "futureaction(1), 2", "futureaction(1) and x"):
		with pytest.raises(SerializationError):
			to_string(multi(Opaque(text), A), prefer_source)
	stale = Opaque("futureaction(1)", source="OSK.close(); OSK.move()")
	assert to_string(multi(stale, A), prefer_source) == f"futureaction(1) and {a}"
	# A comparison takes a name and a number, so even a readable call is refused.
	with pytest.raises(SerializationError):
		to_string(AtLeast(Constant("RT"), Opaque("futureaction(1)")), prefer_source)


def test_builders_flatten():
	assert multi(multi(A, B), C) == MultiAction((A, B, C))
	assert macro(A) == A


@pytest.mark.parametrize(("value", "text"), [
	(1, "1"), (1.0, "1.0"), (0.00001, "0.00001"), (1e20, "100000000000000000000.0"), (-0.5, "-0.5"),
])
def test_numbers_are_written_without_exponents(value, text):
	assert to_string(Number(value)) == text
	assert parse_action_strict(text) == Number(value)


def test_integer_and_float_are_different():
	assert Number(1) != Number(1.0)


@pytest.mark.parametrize(("body", "value"), [
	(r"Mel\xe9e", "Melée"), (r"C:\path", r"C:\path"), (r"\\", "\\"), (r"\n\t\101", "\n\tA"),
	(r"\u00e9\U0001f600", "é😀"), (r"\N{BULLET}", "•"), (r"\xZZ", r"\xZZ"), (r"\N{nope}", r"\N{nope}"),
])
def test_escapes(body, value):
	assert decode_escapes(body) == value


def test_random_strings_survive():
	rng = random.Random(1)
	for _ in range(3000):
		value = "".join(rng.choice("\\\\'\"nxuN{}0 7a\n\t\x00\x85é😀") for _ in range(rng.randrange(9)))
		literal = encode_string(value)
		assert parse_action_strict(literal) == String(value), literal


def test_random_trees_survive():
	rng = random.Random(2)

	def term(depth):
		kind = rng.randrange(5 if depth else 4)
		return [
			lambda: Constant("KEY_A", rng.choice([None, "Keys"])), lambda: Number(rng.randrange(-9, 9)),
			lambda: Number(rng.uniform(-1, 1) * 10 ** rng.randrange(-9, 20)), lambda: String("it's \\"),
			lambda: Call(rng.choice(["mode", "dpad"]), tuple(expression(depth - 1) for _ in range(rng.randrange(4)))),
		][kind]()

	def expression(depth):
		def together():
			return multi(*(term(depth) for _ in range(rng.choice([1, 1, 2, 3]))))
		return macro(*(together() for _ in range(rng.choice([1, 1, 2]))))

	for _ in range(2000):
		tree = expression(4)
		assert parse_action_strict(to_string(tree)) == tree
