"""Loading the optional ~/.config/scc-cc/custom.py.

Two things were wrong here at once. The loader used imp.load_source, and
Python removed imp in 3.12 -- so on any current interpreter the feature raised
ModuleNotFoundError: No module named 'imp' before it ever reached the user's
file. And since v0.6.1.0 renamed the package, a custom.py written earlier (or
for upstream sc-controller) imports `scc`, which this program no longer
provides; "No module named 'scc'" does not tell anyone what to do about that.
"""
import logging

import pytest

from scc_cc.custom import load_custom_module


@pytest.fixture
def cfg(tmp_path, monkeypatch):
	monkeypatch.setattr("scc_cc.custom.get_config_path", lambda: str(tmp_path))
	return tmp_path


def test_no_custom_file_is_the_normal_case(cfg, caplog):
	with caplog.at_level(logging.DEBUG):
		assert load_custom_module(logging.getLogger("t")) is False
	assert caplog.text == "", "said something about a file that is not there"


def test_a_working_custom_module_is_executed(cfg):
	(cfg / "custom.py").write_text("import sys\nsys.custom_module_ran = True\n")
	import sys

	if hasattr(sys, "custom_module_ran"):
		del sys.custom_module_ran
	assert load_custom_module(logging.getLogger("t")) is True
	assert getattr(sys, "custom_module_ran", False) is True
	del sys.custom_module_ran


def test_importing_the_old_package_name_is_explained(cfg, caplog):
	"""The point of the warning: say what to change, not just what failed.

	Note it is logged BEFORE the import is attempted, and deliberately so. On a
	machine that also has upstream sc-controller installed, `import scc`
	SUCCEEDS -- and silently pulls a different program's code into this one,
	which is worse than an error. The explanation has to appear either way, so
	this asserts on the log rather than on whether loading happened to work.
	"""
	(cfg / "custom.py").write_text("from scc.actions import Action\n")
	with caplog.at_level(logging.DEBUG):
		load_custom_module(logging.getLogger("t"))

	assert "no longer provides" in caplog.text
	assert "import scc_cc" in caplog.text, "did not say what to change it to"
	assert "renamed in v0.6.1.0" in caplog.text, "did not say why"


def test_the_warning_appears_even_when_the_old_import_succeeds(cfg, caplog, monkeypatch):
	"""Simulates a machine with upstream installed, where `import scc` works.
	Without the warning this is a silent cross-import of another codebase.
	"""
	import sys, types

	monkeypatch.setitem(sys.modules, "scc", types.ModuleType("scc"))
	(cfg / "custom.py").write_text("import scc\n")
	with caplog.at_level(logging.DEBUG):
		assert load_custom_module(logging.getLogger("t")) is True, "should still load"
	assert "no longer provides" in caplog.text, "loaded someone else's package silently"


@pytest.mark.parametrize("line", [
	"import scc",
	"import scc.actions",
	"from scc import actions",
	"from scc.actions import Action",
	"\timport scc.osd",
])
def test_every_shape_of_the_old_import_is_recognised(cfg, caplog, line):
	(cfg / "custom.py").write_text(line + "\n")
	with caplog.at_level(logging.DEBUG):
		load_custom_module(logging.getLogger("t"))
	assert "no longer provides" in caplog.text, "missed %r" % line


def test_the_new_name_is_not_mistaken_for_the_old_one(cfg, caplog):
	"""scc_cc starts with scc; the check must not fire on a correct file."""
	(cfg / "custom.py").write_text("from scc_cc.actions import Action\n")
	with caplog.at_level(logging.DEBUG):
		assert load_custom_module(logging.getLogger("t")) is True
	assert "no longer provides" not in caplog.text


def test_a_broken_custom_module_does_not_stop_startup(cfg, caplog):
	"""Losing an optional custom action is a smaller harm than refusing to
	start, and the log says exactly what went wrong.
	"""
	(cfg / "custom.py").write_text("raise RuntimeError('boom')\n")
	with caplog.at_level(logging.DEBUG):
		assert load_custom_module(logging.getLogger("t")) is False
	assert "boom" in caplog.text
	assert "Continuing without it" in caplog.text


def test_the_loader_does_not_use_the_removed_imp_module(cfg):
	"""imp was removed in Python 3.12, so the whole feature used to raise
	before reaching the user's file.
	"""
	import scc_cc.custom as c

	assert "imp" not in [m.split(".")[0] for m in dir(c) if not m.startswith("_")]
	(cfg / "custom.py").write_text("x = 1\n")
	assert load_custom_module(logging.getLogger("t")) is True
