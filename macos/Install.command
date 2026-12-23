#!/bin/zsh
cd -- "${0:A:h}" || exit 1
python3 patch.py install "$@"
result=$?
if [[ -t 0 ]]; then read -r '?按回车键关闭…'; fi
exit $result
