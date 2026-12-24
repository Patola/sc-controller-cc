# SPDX-FileCopyrightText: 2026 Cláudio Sampaio
# SPDX-License-Identifier: MIT
"""Parser for the action expression language.

It implements the grammar in `docs/action-grammar.md`, one method per level,
loosest first:

	parse_expression      steps of a macro, separated by `;`
	parse_multi           simultaneous actions, separated by `and` or a newline
	parse_term            a call, a name, a number or a string
	parse_arguments       the inside of a call, each argument an expression

Actions at the same level become siblings under a single node, however many
there are. An operator with nothing after it is dropped, and blank space around
an expression, newlines included, is ignored.

`RT >= 0.7` is read only as an argument of `mode`; see
`sccprofile.nodes.AtLeast`. Dotted calls such as `OSK.close()` are not read, and
are kept as `Opaque` text.

Clean-room: written from the grammar document and the profile corpus, with no
reference to the implementation in `scc_cc`.
"""

from .errors import ParseError
from .lexer import Token, TokenKind, tokenize
from .nodes import AtLeast, Call, Constant, Macro, MultiAction, Node, Number, Opaque, String
from .registry import is_known_keyword

#: Tokens that can follow an operator and still leave it dangling rather than
#: beginning another term.
_ENDERS = frozenset({TokenKind.RPAREN, TokenKind.COMMA, TokenKind.EOF})

#: Tokens that join terms, and so are never the end of one.
_OPERATORS = frozenset({TokenKind.AND, TokenKind.SEMICOLON, TokenKind.NEWLINE})


class Parser:
	"""A single pass over one action expression.

	Use `parse_action` or `parse_action_strict` rather than this directly;
	it is public so that an editor can report a position.
	"""

	def __init__(self, text: str) -> None:
		self.text = text
		self.tokens: list[Token] = tokenize(text)
		self.index = 0

	# -- token stream ----------------------------------------------------

	@property
	def current(self) -> Token:
		return self.tokens[self.index]

	def advance(self) -> Token:
		token = self.tokens[self.index]
		if token.kind is not TokenKind.EOF:
			self.index += 1
		return token

	def expect(self, kind: TokenKind) -> Token:
		if self.current.kind is not kind:
			raise ParseError(
				f"expected {kind} but found {self.current.kind}",
				self.text,
				self.current.position,
			)
		return self.advance()

	def skip_newlines(self) -> None:
		"""Step over newlines where a term, not an operator, is expected.

		A newline is an operator, but one that may also be mere layout: the
		expression may start on the line after an opening bracket, and an
		argument may start on the line after its comma. Where a term is
		expected a newline can only be layout, so it is skipped there and
		nowhere else.
		"""
		while self.current.kind is TokenKind.NEWLINE:
			self.advance()

	# -- grammar ---------------------------------------------------------

	def parse(self) -> Node:
		"""Read one whole expression and require that nothing follows it."""
		node = self.parse_expression()
		self.skip_newlines()
		if self.current.kind is not TokenKind.EOF:
			raise ParseError(
				f"unexpected {self.current.kind} after the expression",
				self.text,
				self.current.position,
			)
		return node

	def parse_expression(self) -> Node:
		"""sequence: one or more `and`-groups joined by `;`."""
		self.skip_newlines()
		start = self.current.position
		parts = [self.parse_multi()]
		while self.current.kind is TokenKind.SEMICOLON:
			self.advance()
			self.skip_newlines()
			if self.current.kind in _ENDERS:
				break  # dangling ';', tolerated and ignored
			parts.append(self.parse_multi())
		if len(parts) == 1:
			return parts[0]
		return Macro(actions=tuple(parts), source=self._slice(start))

	def parse_multi(self) -> Node:
		"""One or more terms joined by `and`, or by a newline, which means `and`."""
		start = self.current.position
		parts = [self.parse_term()]
		while self.current.kind in (TokenKind.AND, TokenKind.NEWLINE):
			# actions.md lays out long expressions with 'and' on a line of its
			# own, so newlines around one 'and' are layout. Two are an error.
			self.skip_newlines()
			explicit = self.current.kind is TokenKind.AND
			if explicit:
				self.advance()
				self.skip_newlines()
			if self.current.kind in _ENDERS:
				break  # dangling, tolerated and ignored
			if self.current.kind is TokenKind.SEMICOLON and not explicit:
				break  # a newline before ';' is layout
			parts.append(self.parse_term())
		if len(parts) == 1:
			return parts[0]
		return MultiAction(actions=tuple(parts), source=self._slice(start))

	def parse_term(self) -> Node:
		"""call, constant, number or string."""
		token = self.current
		if token.kind is TokenKind.NUMBER:
			self.advance()
			value = token.value
			if not isinstance(value, (int, float)):  # pragma: no cover - lexer guarantees it
				raise ParseError("malformed number", self.text, token.position)
			return Number(value=value, source=token.text)
		if token.kind is TokenKind.STRING:
			self.advance()
			return String(value=str(token.value), source=token.text)
		if token.kind is TokenKind.IDENT:
			return self.parse_ident()
		raise ParseError(
			f"expected an action, a constant, a number or a string but found {token.kind}",
			self.text,
			token.position,
		)

	def parse_ident(self) -> Node:
		"""An identifier, which begins either a call or a constant."""
		start = self.current.position
		name = self.expect(TokenKind.IDENT).text
		if self.current.kind is TokenKind.LPAREN:
			self.advance()
			args = self.parse_arguments(name)
			self.expect(TokenKind.RPAREN)
			source = self._slice(start)
			if not is_known_keyword(name):
				return Opaque(text=source, reason=f"unknown keyword {name!r}", source=source)
			return Call(keyword=name, args=args, source=source)
		if self.current.kind is TokenKind.DOT:
			self.advance()
			member = self.expect(TokenKind.IDENT).text
			return Constant(name=member, namespace=name, source=self._slice(start))
		return Constant(name=name, source=self._slice(start))

	def parse_arguments(self, keyword: str) -> tuple[Node, ...]:
		"""The inside of an argument list, which may be empty.

		A trailing comma is not accepted. The grammar does not allow one, and
		an expression this library will not read is kept whole rather than
		guessed at, so nothing is lost by refusing it here.
		"""
		self.skip_newlines()
		if self.current.kind is TokenKind.RPAREN:
			return ()
		parse_argument = self.parse_mode_argument if keyword == "mode" else self.parse_expression
		args = [parse_argument()]
		while self.current.kind is TokenKind.COMMA:
			self.advance()
			self.skip_newlines()
			args.append(parse_argument())
		self.skip_newlines()
		return tuple(args)

	def parse_mode_argument(self) -> Node:
		"""An expression, or an input compared with a number, as in `RT >= 0.7`."""
		self.skip_newlines()
		start = self.current.position
		# The last token is always EOF, so there is one after an identifier.
		if self.current.kind is not TokenKind.IDENT or self.tokens[self.index + 1].kind is not TokenKind.AT_LEAST:
			return self.parse_expression()
		name = self.advance()
		self.advance()
		number = self.expect(TokenKind.NUMBER)
		if not isinstance(number.value, (int, float)):  # pragma: no cover - lexer guarantees it
			raise ParseError("malformed number", self.text, number.position)
		return AtLeast(
			input=Constant(name=name.text, source=name.text),
			value=Number(value=number.value, source=number.text),
			source=self._slice(start),
		)

	def _slice(self, start: int) -> str:
		"""The text the tokens from `start` to here were read from.

		A dangling operator at the end is left out. It is harmless only where it
		stands: an editor may move the node to where something follows it, and
		`a and b and` followed by `; c` cannot be read back.
		"""
		last = self.index - 1
		while self.tokens[last].kind in _OPERATORS:
			last -= 1
		return self.text[start : self.tokens[last].position + len(self.tokens[last].text)]


def parse_action_strict(text: str) -> Node:
	"""Read `text` as an action expression, raising `ParseError` if it will not.

	Use this where a syntax error should be reported, such as while the user
	is typing one. Use `parse_action` where a file is being loaded.

	An undocumented keyword is not a syntax error: it becomes an `Opaque` node
	in place, here as in `parse_action`.
	"""
	return Parser(text).parse()


def parse_action(text: str) -> Node:
	"""Read `text` as an action expression, never raising.

	An expression this library cannot read becomes an `Opaque` node holding
	the original text, which writes back byte-identically. It may be a mistake,
	or something a later version of the program understands; either way it is
	the user's, and not this library's to discard.
	"""
	try:
		return parse_action_strict(text)
	except ParseError as exc:
		return Opaque(text=text, reason=exc.message, source=text)
	except RecursionError:
		return Opaque(text=text, reason="nested too deeply", source=text)
