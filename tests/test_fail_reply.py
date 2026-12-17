"""Failure replies must be exactly one line.

The control protocol is line-oriented: scc_cc/gui/daemon_manager.py splits what it
reads on newlines and dispatches each line as its own reply. Three error paths
wrote traceback.format_exc() straight into it, so a client received only
"Traceback (most recent call last):" -- the cause stripped off -- and the
remaining traceback lines were then parsed as further protocol replies.

That is why issue #22 ("Unable to open OSD on latest main") arrived with an
empty traceback and could not be diagnosed from the report. The traceback now
goes to the daemon log, whole; the client gets one displayable line.
"""
import io
import logging

import pytest

SCCDaemon = pytest.importorskip("scc_cc.sccdaemon").SCCDaemon


class FakeClient:
	def __init__(self):
		self.wfile = io.BytesIO()

	def sent(self):
		return self.wfile.getvalue()


def test_a_traceback_is_collapsed_to_one_line():
	"""The bug itself, with a real traceback rather than a stand-in."""
	c = FakeClient()
	try:
		raise ValueError("Unknown source: NONSENSE")
	except ValueError as e:
		SCCDaemon._fail(c, e, exc_info=True)

	data = c.sent()
	assert data.endswith(b"\n")
	assert data.count(b"\n") == 1, "reply spans %d lines: %r" % (data.count(b"\n"), data)
	assert b"Unknown source: NONSENSE" in data, "the cause did not reach the client"


def test_a_multi_line_reason_cannot_split_the_reply():
	"""Anything newline-bearing, however it got there."""
	c = FakeClient()
	# one trailing newline, none inside
	SCCDaemon._fail(c, "Traceback (most recent call last):\n  File x\nValueError: boom")
	data = c.sent()
	assert data.count(b"\n") == 1, repr(data)
	assert b"ValueError: boom" in data, "the useful part was dropped instead of joined"


def test_socket_supplied_text_cannot_inject_a_reply():
	"""Some reasons are built from what arrived over the socket, so a crafted
	source name must not be able to append a line the client would dispatch as
	a protocol message of its own.
	"""
	c = FakeClient()
	hostile = "STICK\nController added: evil 1:1 0 /tmp/x"
	SCCDaemon._fail(c, "Cannot lock %s" % (hostile,))

	data = c.sent()
	assert data.count(b"\n") == 1, "injected a second reply line: %r" % data
	assert not data.startswith(b"Fail: Cannot lock STICK\n")


def test_non_ascii_survives():
	"""The old code round-tripped through unicode_escape and latin1, which
	mangled anything outside ASCII (a profile name, for instance).
	"""
	c = FakeClient()
	SCCDaemon._fail(c, "Profile 'Ação' not found")
	assert "Ação" in c.sent().decode("utf-8")


def test_an_empty_reason_still_says_something():
	c = FakeClient()
	SCCDaemon._fail(c, "")
	assert c.sent() == b"Fail: unknown error\n"


def test_the_traceback_reaches_the_log(caplog):
	"""Collapsing the reply must not lose the detail -- it moves to the log."""
	c = FakeClient()
	with caplog.at_level(logging.DEBUG):
		try:
			raise RuntimeError("the actual cause")
		except RuntimeError as e:
			SCCDaemon._fail(c, e, exc_info=True)

	assert "Traceback" in caplog.text, "no traceback in the daemon log"
	assert "the actual cause" in caplog.text


def test_the_reply_is_still_the_protocol_s_fail(caplog):
	"""Clients match on this prefix; changing it would break them silently."""
	c = FakeClient()
	SCCDaemon._fail(c, "nope")
	assert c.sent() == b"Fail: nope\n"
