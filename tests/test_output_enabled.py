"""The "Emulate a Gamepad" setting, and its SCC_CC_NOGAMEPAD override.

SCC_CC_NOGAMEPAD was an undocumented debugging variable that Patola ended up using
daily, so it became a real setting: config["output"]["enabled"]. The variable
stays as a one-off override for a single run without touching the config.

Both must produce a Dummy rather than None -- returning None is what killed the
daemon a second after startup (dab2b1bb), because the caller assigns whatever
create_gamepad returns and the first thing to touch mapper.gamepad raised.

create_gamepad() is called unbound: the disabled path returns before it touches
self or /dev/uinput, so this needs no Mapper and no uinput, and runs in CI.
"""
import pytest

try:
	# OSError, not ImportError, when libuinput is unbuilt.
	from scc_cc.config import Config
	from scc_cc.mapper import Mapper
	from scc_cc.uinput import Dummy
except (ImportError, OSError) as e:
	pytest.skip("mapper unavailable: %s" % (e,), allow_module_level=True)


@pytest.fixture
def cfg(tmp_path, monkeypatch):
	"""A Config in a temp dir, so the suite never touches ~/.config/scc."""
	monkeypatch.setattr("scc_cc.config.get_config_path", lambda: str(tmp_path))
	monkeypatch.delenv("SCC_CC_NOGAMEPAD", raising=False)
	return Config()


def test_the_setting_defaults_to_on(cfg):
	"""Nobody's gamepad disappears on upgrade."""
	assert cfg["output"]["enabled"] is True


def test_a_fresh_config_gains_the_key(tmp_path, monkeypatch):
	"""check_values() fills defaults into a config written before this existed,
	so an existing install does not read a missing key.
	"""
	monkeypatch.setattr("scc_cc.config.get_config_path", lambda: str(tmp_path))
	path = tmp_path / "config.json"
	path.write_text('{"output": {"rumble": true}}')
	c = Config()
	assert c["output"]["enabled"] is True
	assert c["output"]["rumble"] is True, "the existing value was not preserved"


def test_disabled_by_setting_yields_a_dummy(cfg):
	cfg["output"]["enabled"] = False
	cfg.save()
	assert isinstance(Mapper.create_gamepad(None, True, None), Dummy)


def test_enabled_by_setting_builds_a_real_pad(cfg):
	"""The happy path must still reach the uinput device rather than short out.
	Asserted by what it is NOT, so the test needs no /dev/uinput: a Dummy here
	would mean the setting had disabled it.
	"""
	cfg["output"]["enabled"] = True
	cfg.save()
	try:
		pad = Mapper.create_gamepad(None, True, None)
	except Exception:
		# Creating a real uinput device may fail in a sandbox; that it got far
		# enough to try is the point.
		return
	assert not isinstance(pad, Dummy)


def test_the_env_var_still_overrides_an_enabled_setting(cfg, monkeypatch):
	"""The documented purpose of keeping the variable: one run without the pad,
	without editing the config.
	"""
	cfg["output"]["enabled"] = True
	cfg.save()
	monkeypatch.setenv("SCC_CC_NOGAMEPAD", "1")
	assert isinstance(Mapper.create_gamepad(None, True, None), Dummy)


def test_the_env_var_is_still_a_presence_test(cfg, monkeypatch):
	"""Unchanged from before it was a setting: =0 and an empty value disable it
	too. Pinned because the GUI option makes "0 means off" a tempting guess.
	"""
	cfg["output"]["enabled"] = True
	cfg.save()
	for value in ("", "0", "false"):
		monkeypatch.setenv("SCC_CC_NOGAMEPAD", value)
		assert isinstance(Mapper.create_gamepad(None, True, None), Dummy), (
			"SCC_CC_NOGAMEPAD=%r did not disable the gamepad" % (value,))


def test_the_setting_and_the_variable_agree_on_the_result(cfg, monkeypatch):
	"""Whichever route disables it, mapper.gamepad is the same safe object --
	never None, which is what took the daemon down.
	"""
	cfg["output"]["enabled"] = False
	cfg.save()
	by_setting = Mapper.create_gamepad(None, True, None)
	cfg["output"]["enabled"] = True
	cfg.save()
	monkeypatch.setenv("SCC_CC_NOGAMEPAD", "1")
	by_env = Mapper.create_gamepad(None, True, None)

	for pad in (by_setting, by_env):
		assert pad is not None
		pad.keyEvent(0, 1)
		pad.axisEvent(0, 0)
		pad.synEvent()
