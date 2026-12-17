"""Keep the suite out of the real home directory.

Building a real ActionEditor constructs a Config(), which creates and writes
the user's configuration directory. That was invisible while this fork used
~/.config/scc -- the directory already existed, so a test run just rewrote a
file there -- and became obvious the moment the directory was renamed and the
suite created a brand new ~/.config/scc-cc on someone's machine.

XDG_CONFIG_HOME is redirected for the whole session, so no test can reach the
real one whether or not it remembers to patch anything. Tests that patch
get_config_path or set XDG_CONFIG_HOME themselves are unaffected: a per-test
monkeypatch wins over this.
"""
import pytest


@pytest.fixture(autouse=True, scope="session")
def _isolate_config_dir(tmp_path_factory):
	import os

	home = tmp_path_factory.mktemp("xdg-config-home")
	old = os.environ.get("XDG_CONFIG_HOME")
	os.environ["XDG_CONFIG_HOME"] = str(home)
	yield
	if old is None:
		os.environ.pop("XDG_CONFIG_HOME", None)
	else:
		os.environ["XDG_CONFIG_HOME"] = old
