#!/bin/bash

# Ensure correct cwd
cd "$(dirname "$0")"

# Set PATH
SCRIPTS="$(pwd)/scripts"
export PATH="$SCRIPTS":"$PATH"
export PYTHONPATH=".":"$PYTHONPATH"
export SCC_CC_SHARED="$(pwd)"

# scripts/scc-daemon stopped existing when the project moved to pyproject.toml
# entry points (5d8aa461), so this script had been invoking a path that was not
# there. The module runs standalone.
if [ "$1" == "lldb" ] ; then
	shift
	lldb python3 -- -m scc_cc.bin.scc_daemon debug $@
else
	python3 -m scc_cc.bin.scc_daemon $@
fi
