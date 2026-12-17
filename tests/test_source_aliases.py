"""Reading a configuration written by upstream sc-controller.

The two projects' vocabularies diverged: upstream renamed STICK to LSTICK on
2026-08-16 and turned the pad names into StrEnums. Eight days later, issue #22
arrived -- "unable to open OSD on latest main" -- from upstream's maintainer,
running this fork from source with a config his own builds had written. Our
daemon rejected "LSTICK" as an unknown source, which surfaced as nothing but
`Failed to lock input: Traceback (most recent call last):`.

The alias is deliberately narrow. Upstream's LPAD/RPAD name the TOUCHPADS
there, while here they are genuine button names (SCButtons.LPAD), so
translating them would silently rebind rather than fail -- which is worse.
"""
import pytest

try:
	from scc_cc.config import Config
	from scc_cc.constants import STICK, SCButtons
	from scc_cc.sccdaemon import SCCDaemon
except (ImportError, OSError) as e:
	pytest.skip("daemon unavailable: %s" % (e,), allow_module_level=True)


@pytest.fixture
def cfg(tmp_path, monkeypatch):
	monkeypatch.setattr("scc_cc.config.get_config_path", lambda: str(tmp_path))
	return Config()


def test_the_daemon_accepts_upstreams_stick_name():
	"""The exact input that produced issue #22's error."""
	assert SCCDaemon.source_to_constant(b"LSTICK") == STICK


def test_our_own_name_is_untouched():
	assert SCCDaemon.source_to_constant(b"STICK") == STICK


def test_a_config_written_by_upstream_is_translated_on_read(cfg):
	"""Aliasing only in the daemon would fix the lock and leave the menu dead:
	osd/menu.py compares _control_with against the event source and gates d-pad
	navigation on it being STICK, so "LSTICK" would navigate with nothing. The
	translation has to happen where the value is read.
	"""
	ccfg = cfg.get_controller_config("sc2")
	ccfg["menu_control"] = "LSTICK"
	cfg.save()

	fresh = Config()
	assert fresh.get_controller_config("sc2")["menu_control"] == STICK


def test_every_menu_setting_is_translated(cfg):
	for key in Config.ALIASED_KEYS:
		ccfg = cfg.get_controller_config("sc2")
		ccfg[key] = "LSTICK"
		cfg.save()
		assert Config().get_controller_config("sc2")[key] == STICK, key


def test_unaffected_values_are_left_alone(cfg):
	ccfg = cfg.get_controller_config("sc2")
	ccfg["menu_control"] = "STICK"
	ccfg["menu_confirm"] = "A"
	ccfg["menu_cancel"] = "B"
	cfg.save()

	fresh = Config().get_controller_config("sc2")
	assert (fresh["menu_control"], fresh["menu_confirm"], fresh["menu_cancel"]) == ("STICK", "A", "B")


def test_the_pad_names_are_deliberately_not_aliased():
	"""Upstream's LPAD/RPAD are the touchpads; here they are buttons. Silently
	translating them would rebind a menu control rather than report a problem,
	so they must stay out of the alias table.
	"""
	assert "LPAD" not in Config.SOURCE_ALIASES
	assert "RPAD" not in Config.SOURCE_ALIASES
	assert SCCDaemon.source_to_constant(b"LPAD") == SCButtons.LPAD


def test_a_genuinely_unknown_source_still_fails_loudly():
	with pytest.raises(ValueError):
		SCCDaemon.source_to_constant(b"NONSENSE")
