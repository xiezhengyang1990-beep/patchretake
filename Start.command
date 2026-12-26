#!/bin/zsh -f
# The interpreter and installed dependencies belong to the operator.
set -eu
cd -- "${0:A:h}"
if ! command -v python3 >/dev/null || ! python3 -I -B -c 'import sys;sys.exit(sys.version_info < (3,9))'; then
  echo 'Python 3.9+ is required. 请先安装 Python 3.9 或更高版本。'
  exit 2
fi
lang=en
[[ "${0:t}" == "启动验收.command" ]] && lang=zh
exec python3 -I -B ./PatchRetake.pyz ui --lang "$lang" --workspace "$PWD/examples/store" "$@"
