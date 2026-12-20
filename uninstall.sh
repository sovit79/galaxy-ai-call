#!/data/data/com.termux/files/usr/bin/bash
# aicall-termux 제거
set -u
DEST="${AICALL_HOME:-$HOME/.local/share/aicall}"
BINDIR="${PREFIX:-/data/data/com.termux/files/usr}/bin"

"$BINDIR/aicall-server" stop 2>/dev/null || true
pkill -f "[r]ishd.py" 2>/dev/null || true
rm -f "$BINDIR/aicall" "$BINDIR/aicall-server"
rm -f "$HOME/bin/aicall" "$HOME/bin/aicall-server" "$HOME/bin/rishx" "$HOME/bin/rishd.py" "$HOME/bin/aicall-watchdog"
if command -v crontab >/dev/null 2>&1; then
  crontab -l 2>/dev/null | grep -v "aicall-watchdog" | crontab - 2>/dev/null || true
fi
rm -rf "$DEST"
python3 - "$HOME/.bashrc" <<'PY' || true
import sys
p = sys.argv[1]
try:
    lines = open(p).read().splitlines(True)
except FileNotFoundError:
    sys.exit(0)
out, skip = [], 0
for ln in lines:
    if "aicall autostart" in ln:
        skip = 2
    if skip:
        skip -= 1
        continue
    out.append(ln)
open(p, "w").write("".join(out))
PY
echo "제거 완료."
echo "  남겨둔 것: ~/.config/aicall (API 키), ~/.aicall (통화 기록)"
echo "  기록까지 지우려면: rm -rf ~/.config/aicall ~/.aicall"
echo "  통화앱을 되돌리려면: cmd role add-role-holder android.app.role.DIALER <원래 앱>"
