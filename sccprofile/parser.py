"""Parser for the action expression language.

The grammar is the one in `docs/action-grammar.md`:

	expression  = sequence
	sequence    = term [ operator sequence ]
	operator    = "and" | ";" | newline
	term        = call | constant | number | string
	call        = identifier "(" [ arguments ] ")"
	arguments   = expression { "," expression }
	constant    = identifier [ "." identifier ]

plus one form the document does not have yet, `RT >= 0.7` as an argument of
`mode` (see `sccprofile.nodes.AtLeast`), and with the precedence the same document spells out: `;` binds looser than
`and`, a newline means the same thing as `and`, both associate left to right,
and a run of one operator produces one flat node rather than a nest. So the
two operators get a level each here, `;` outside `and`.

A dangling operator at the end of an expression is tolerated and ignored, as
are leading and trailing whitespace and newlines.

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
		"""The text the tokens from `start` to here were read from."""
		end = self.tokens[self.index - 1].position + len(self.tokens[self.index - 1].text)
		return self.text[start:end]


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
	the original text, which writes back byte-identically. That is the
	requirement in `docs/action-grammar.md`, and the reason for it is that a
	profile may contain actions newer than the program reading it.
	"""
	try:
		return parse_action_strict(text)
	except ParseError as exc:
		return Opaque(text=text, reason=exc.message, source=text)
	except RecursionError:
		return Opaque(text=text, reason="nested too deeply", source=text)
