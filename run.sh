#!/usr/bin/env bash
set -euo pipefail

Red='\033[0;31m'
Green='\033[0;32m'
Yellow='\033[0;33m'
Purple='\033[0;35m'
NoColor='\033[0m'

function testDeps() {
	# Tests if dependencies are present on the system before attempting to build
#	if ! command -v python3-config >/dev/null; then
#		echo -e "${Red}python3-config not found, install it. ${Yellow}The package may be named python3-dev / python-dev on your distribution!${NoColor}"
#		exit 1
#	fi
#	if ! python -c "import importlib.util; exit(0 if importlib.util.find_spec('usb1') is not None else 1)"; then
#		echo -e "${Red}python3-libusb1 not found, install it. ${Yellow}The package may be named python-libusb1 on your distribution!${NoColor}"
#		exit 1
#	fi
	if ! python -c "import importlib.util; exit(0 if importlib.util.find_spec('setuptools') else 1)"; then
		echo -e "${Red}python3-setuptools not found, install it. ${Yellow}The package may be named python-setuptools on your distribution!${NoColor}"
		exit 1
	fi
#	if ! python -c "import importlib.util; exit(0 if importlib.util.find_spec('gi') else 1)"; then
#		echo -e "${Red}python3-gi not found, install it. ${Yellow}The package may be named python-gi on your distribution!${NoColor}"
#		exit 1
#	fi
#	if ! python -c "import importlib.util; exit(0 if importlib.util.find_spec('cairo') is not None else 1)"; then
#		echo -e "${Red}python3-gi-cairo not found, install it. ${Yellow}The package may be named python3-gobject or python-gobject on your distribution!${NoColor}"
#		exit 1
#	fi
#	if ! python -c "import importlib.util; exit(0 if importlib.util.find_spec('ioctl_opt') is not None else 1)"; then
#		echo -e "${Red}python3-ioctl-opt not found, install it. ${Yellow}The package may be named or python-ioctl-opt on your distribution, ioctl-opt on PyPi!${NoColor}"
#		exit 1
#	fi
#	if ! python -c "import importlib.util; exit(0 if importlib.util.find_spec('evdev') is not None else 1)"; then
#		echo -e "${Red}python3-evdev not found, install it. ${Yellow}The package may be named or python-evdev on your distribution!${NoColor}"
#		exit 1
#	fi
	# https://stackoverflow.com/a/48006925/8962143
	#import gi
	#gi.require_version("Gtk", "3.0")
	#from gi.repository import Gtk
	# + Another gi.require_version('Rsvg', '2.0') -> Rsvg -> gir1.2-rsvg-2.0 on Debian
#	if ! python -c "import importlib.util; exit(0 if (lambda: (__import__('gi').require_version('Gtk', '3.0') or __import__('gi').repository.Gtk)) is not None else 1)"; then
#		echo -e "${Red}gi.Gtk not found, install it. ${Yellow}The package may be named gtk3 or gir1.2-gtk-3.0 on your distribution!${NoColor}"
#		exit 1
#	fi
	if ! command -v x86_64-pc-linux-gnu-gcc >/dev/null; then
		echo -e "${Red}x86_64-pc-linux-gnu-gcc not found, install it. ${Yellow}The package is usually named gcc!${NoColor}"
		exit 1
	fi
}

testDeps

# Ensure correct cwd
cd "$(dirname "$0")"

#export PYTHONPATH="${PWD}:${PWD}/env:${PYTHONPATH-}"
export PYTHONPATH=".":"${PYTHONPATH-}"
export SCC_CC_SHARED="${PWD}"

# Icons are data_files, so `pip install --prefix .env` puts them under
# .env/share -- a prefix nothing searches. The icon theme therefore never saw
# anything this script built, and the window and tray silently fell back to
# whatever an installed package had left in /usr/share: rebuilding an icon
# looked like a no-op, and once the package was uninstalled there was no icon
# to find at all. Prepending our own prefix is what makes ./run.sh able to
# test icon changes. The fallback value is the XDG default, for the case where
# XDG_DATA_DIRS is unset -- overriding it with just our prefix would hide every
# system icon the GUI also uses.
export XDG_DATA_DIRS="${PWD}/.env/share:${XDG_DATA_DIRS:-/usr/local/share:/usr/share}"
#export PATH="${PWD}/.env/bin:${PATH}"

# Stale in-place extension builds in the repo root shadow the ones this script
# is about to build: scc_cc.tools.find_library searches the repo root BEFORE the
# environment's site-packages, so a libuinput.so left over from an old
# `build_ext --inplace` wins. One from June silently beat every rebuild for two
# months, and C changes looked like they had no effect at all -- the .so in
# .env was correct and current, and simply never loaded.
rm -f ./lib*.so

# build/ as well as dist/: setuptools copies from the build tree, so one left
# over from before the scc -> scc_cc rename produced a wheel containing BOTH
# packages -- which would have put a top-level scc/ back into site-packages and
# undone the whole point of the namespace split. Same family as the stale .so
# above: a build directory that outlives the layout it was made from.
rm -rf build dist
python -m venv .env
source .env/bin/activate
pip install -r requirements.txt
pip install build
python -m build --wheel
#python -m installer --destdir=".env" dist/*.whl
pip install --prefix ".env" dist/*.whl --force-reinstall

# Start either the daemon in debug mode if first parameter is 'debug', or the regular sc-controller-cc app
if [[ ${1-} == 'daemon' ]]; then
	# Kill any existing daemons before spawning our own
	pkill -f scc-cc-daemon || true
	shift
	scc-cc-daemon debug $@
else
	sc-controller-cc $@
fi
