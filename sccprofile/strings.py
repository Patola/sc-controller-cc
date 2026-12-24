"""Quoted strings in the action expression language.

`docs/action-grammar.md` says a quoted string "is read with the escape
sequences a Python string literal would use, and written the same way, so the
two are inverses and a value survives any number of saves", and that "a
backslash that begins no valid escape, as in `'C:\\path'`, is kept as written
rather than rejected".

Both halves live here so they stay a matched pair. Python's own
`ast.literal_eval` would read such a literal, but it is the wrong tool: an
invalid escape makes it emit a SyntaxWarning that a library has no business
emitting, and it would leave the writing half with nothing to be the inverse
of. Decoding and encoding are therefore written out, side by side, where a
change to one is visible from the other.

Clean-room: written from the grammar document and from Python's own string
literal rules, with no reference to the implementation in `scc_cc`.
"""

import unicodedata

#: Escapes that stand for a single character, as in a Python string literal.
SIMPLE_ESCAPES = {
	"\\": "\\",
	"'": "'",
	'"': '"',
	"a": "\a",
	"b": "\b",
	"f": "\f",
	"n": "\n",
	"r": "\r",
	"t": "\t",
	"v": "\v",
}

#: The reverse of the subset worth writing back as a short escape. Quote
#: characters and the backslash are handled separately, since which quote
#: needs escaping depends on the quote the value is written in.
SHORT_ESCAPES = {
	"\a": "\\a",
	"\b": "\\b",
	"\f": "\\f",
	"\n": "\\n",
	"\r": "\\r",
	"\t": "\\t",
	"\v": "\\v",
}

_OCTAL = "01234567"
_HEX = "0123456789abcdefABCDEF"


def decode_escapes(body: str) -> str:
	"""Read the escape sequences in `body`, the inside of a quoted string.

	`body` must not include the quotes. A backslash that begins no valid
	escape is kept verbatim, backslash and all, which is what Python does and
	what the grammar document requires.
	"""
	out: list[str] = []
	i = 0
	n = len(body)
	while i < n:
		c = body[i]
		if c != "\\":
			out.append(c)
			i += 1
			continue
		if i + 1 >= n:
			# A trailing lone backslash. Nothing to escape, so keep it.
			out.append("\\")
			break
		nxt = body[i + 1]
		if nxt in SIMPLE_ESCAPES:
			out.append(SIMPLE_ESCAPES[nxt])
			i += 2
		elif nxt == "\n":
			# Line continuation: the backslash and the newline both vanish.
			i += 2
		elif nxt in _OCTAL:
			j = i + 1
			while j < n and j < i + 4 and body[j] in _OCTAL:
				j += 1
			out.append(chr(int(body[i + 1 : j], 8)))
			i = j
		elif nxt in ("x", "u", "U"):
			width = {"x": 2, "u": 4, "U": 8}[nxt]
			digits = body[i + 2 : i + 2 + width]
			if len(digits) == width and all(d in _HEX for d in digits):
				code = int(digits, 16)
				if code <= 0x10FFFF:
					out.append(chr(code))
					i += 2 + width
					continue
			# Not a valid escape after all, so keep it as written.
			out.append("\\")
			i += 1
		elif nxt == "N" and body[i + 2 : i + 3] == "{":
			end = body.find("}", i + 3)
			name = body[i + 3 : end] if end != -1 else ""
			try:
				out.append(unicodedata.lookup(name))
			except KeyError:
				out.append("\\")
				i += 1
			else:
				i = end + 1
		else:
			# Unknown escape. Kept as written, not rejected.
			out.append("\\")
			i += 1
	return "".join(out)


def preferred_quote(value: str) -> str:
	"""Pick the quote character to write `value` in.

	Single quotes are the convention and the grammar document says an
	implementation should write them. A value that contains a single quote
	but no double quote reads better in double quotes, which is what the
	three double-quoted strings in the profile corpus are, every one of them
	a name with an apostrophe in it.
	"""
	if "'" in value and '"' not in value:
		return '"'
	return "'"


def encode_string(value: str, quote: str | None = None) -> str:
	"""Write `value` as a quoted string literal, quotes included.

	The inverse of `decode_escapes`: reading what this returns gives `value`
	back, for any `value`, so a string survives any number of saves.
	"""
	if quote is None:
		quote = preferred_quote(value)
	out = [quote]
	for c in value:
		if c == "\\":
			out.append("\\\\")
		elif c == quote:
			out.append("\\" + c)
		elif c in SHORT_ESCAPES:
			out.append(SHORT_ESCAPES[c])
		elif ord(c) < 0x20 or ord(c) == 0x7F or 0x80 <= ord(c) <= 0x9F:
			out.append(f"\\x{ord(c):02x}")
		else:
			out.append(c)
	out.append(quote)
	return "".join(out)
