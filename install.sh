#!/data/data/com.termux/files/usr/bin/bash
# aicall-termux — 한 줄 설치 스크립트
#
#   curl -fsSL https://raw.githubusercontent.com/sovit79/galaxy-ai-call/main/install.sh | bash
#
# 하는 일
#   1) 파일 설치: ~/.local/share/aicall → ~/bin/aicall, ~/bin/aicall-server
#   2) API 키 설정: ~/.config/aicall/config.json (600)
#   3) (선택) uiautomator2 서버 APK, ADBKeyboard APK 설치  ← 화면 읽기 / 한국어 입력
#   4) (선택) 기본 통화앱을 삼성 통화로 변경               ← Bixby 텍스트 통화 사용 조건
#   5) 자동 시작 한 줄을 ~/.bashrc 에 추가
#
# 환경변수
#   AICALL_API_KEY   키를 미리 넘기면 프롬프트를 건너뛴다
#   AICALL_BASE_URL  OpenAI 호환 엔드포인트 (기본: Alibaba Model Studio Token Plan)
#   AICALL_MODEL     모델 ID (기본: qwen3.8-flash)
#   AICALL_HOME      설치 위치 (기본: ~/.local/share/aicall)
#   AICALL_YES=1     모든 선택 질문에 yes
set -uo pipefail

REPO="sovit79/galaxy-ai-call"
BRANCH="main"
DEST="${AICALL_HOME:-$HOME/.local/share/aicall}"
PREFIX_DIR="${PREFIX:-/data/data/com.termux/files/usr}"
BINDIR="$PREFIX_DIR/bin"
HBIN="$HOME/bin"
CONFDIR="$HOME/.config/aicall"
BASE_URL="${AICALL_BASE_URL:-https://token-plan.ap-southeast-1.maas.aliyuncs.com/compatible-mode/v1}"
MODEL="${AICALL_MODEL:-qwen3.8-flash}"
ASSUME_YES="${AICALL_YES:-0}"

U2_APK="https://github.com/openatx/android-uiautomator-server/releases/download/2.4.0/app-uiautomator.apk"
U2_TEST_APK="https://github.com/openatx/android-uiautomator-server/releases/download/2.4.0/app-uiautomator-test.apk"
ADBKB_COMMIT="8dd0b6924e45ac5565f77f13cf8e8eaf47dbb1b0"
ADBKB_APK="https://raw.githubusercontent.com/senzhk/ADBKeyBoard/$ADBKB_COMMIT/ADBKeyboard.apk"
ADBKB_SHA256="e698adea5633135a067b038f9a0cf41baa4de09888713a81593fb2b9682cdc59"

info() { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
ok()   { printf '  \033[1;32m✓\033[0m %s\n' "$*"; }
warn() { printf '  \033[1;33m!\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }
ask()  { [ "$ASSUME_YES" = "1" ] && return 0; printf '  %s [Y/n] ' "$1"; read -r a || true; case "${a:-y}" in n|N|no|NO) return 1;; *) return 0;; esac; }

sh_is_shell() { [ -x "$HOME/rish" ] && "$HBIN/rishx" 'id' 2>/dev/null | grep -q "uid=2000"; }

# ---------------------------------------------------------------- 0. 환경 확인
case "$PREFIX_DIR" in *com.termux*) ;; *) die "Termux 에서 실행해야 합니다 (PREFIX=$PREFIX_DIR)";; esac
command -v python3 >/dev/null || die "python3 가 필요합니다:  pkg install python"
command -v curl    >/dev/null || die "curl 이 필요합니다:  pkg install curl"
command -v tar     >/dev/null || die "tar 가 필요합니다:  pkg install tar"
command -v awk     >/dev/null || die "awk 가 필요합니다:  pkg install coreutils"
ok "Termux / python3 / curl"

# ---------------------------------------------------------------- 1. 파일 설치
info "파일 내려받기 (github.com/$REPO@$BRANCH)"
TMP="$(mktemp -d "${TMPDIR:-$HOME/../usr/tmp}/aicall.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT
curl -fL --retry 3 -sS "https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH" -o "$TMP/src.tgz" \
  || die "다운로드 실패"
mkdir -p "$TMP/x" && tar -xzf "$TMP/src.tgz" -C "$TMP/x" || die "압축 해제 실패"
SRC="$(find "$TMP/x" -maxdepth 1 -mindepth 1 -type d | head -1)"
[ -n "$SRC" ] || die "소스 트리를 찾지 못했습니다"

info "설치 위치: $DEST"
rm -rf "$DEST"; mkdir -p "$DEST"
cp -R "$SRC/bin" "$SRC/callai" "$SRC/docs" "$DEST/"
[ -f "$SRC/README.md" ] && cp "$SRC/README.md" "$SRC/LICENSE" "$DEST/" 2>/dev/null
chmod 755 "$DEST/bin/aicall" "$DEST/bin/aicall-server" "$DEST/bin/aicall-watchdog" "$DEST/bin/rishx"

mkdir -p "$BINDIR" "$HBIN" "$CONFDIR" "$HOME/.aicall"
ln -sf "$DEST/bin/aicall"        "$BINDIR/aicall"
ln -sf "$DEST/bin/aicall-server" "$BINDIR/aicall-server"
ln -sf "$DEST/bin/aicall"        "$HBIN/aicall"
ln -sf "$DEST/bin/aicall-server" "$HBIN/aicall-server"
cp -f "$DEST/bin/rishx"    "$HBIN/rishx"
cp -f "$DEST/bin/rishd.py" "$HBIN/rishd.py"
cp -f "$DEST/bin/aicall-watchdog" "$HBIN/aicall-watchdog"
chmod 755 "$HBIN/rishx" "$HBIN/rishd.py" "$HBIN/aicall-watchdog"
ok "aicall, aicall-server 설치 (rishx/rishd 도우미 포함)"

# ---------------------------------------------------------------- 2. API 키
KEY="${AICALL_API_KEY:-}"
if [ -z "$KEY" ] && [ -f "$HOME/.claude/settings.json" ]; then
  KEY="$(python3 -c "import json;print(json.load(open('$HOME/.claude/settings.json'))['env']['ANTHROPIC_AUTH_TOKEN'])" 2>/dev/null || true)"
  [ -n "$KEY" ] && ok "기존 ~/.claude/settings.json 의 키를 사용합니다"
fi
if [ -z "$KEY" ]; then
  printf '  API 키 (OpenAI 호환, 예: Alibaba Token Plan sk-sp-…): '
  read -rs KEY || true
  printf '\n'
fi
python3 - "$CONFDIR/config.json" "$KEY" "$BASE_URL" "$MODEL" <<'PY'
import json, os, sys
path, key, base, model = sys.argv[1:5]
json.dump({"api_key": key, "base_url": base, "model": model},
          open(path, "w"), indent=2, ensure_ascii=False)
os.chmod(path, 0o600)
print("  ✓ 설정 저장: " + path)
PY

# ---------------------------------------------------------------- 3. 셸 권한(Shizuku)
info "셸(Shizuku) 확인"
if sh_is_shell; then
  ok "rish 동작 (uid=2000)"
else
  warn "rish 를 찾지 못했습니다 — 이 앱은 Shizuku 셸이 있어야 전화를 걸 수 있습니다"
  cat <<'EOS'
     1) Shizuku 앱 설치 후 실행 → '무선 디버깅으로 시작'
     2) Shizuku 앱 → '셸에서 Shizuku 사용' → 안내에 따라 ~/rish 생성
     3) Termux 재시작 후 이 설치 스크립트를 다시 실행하거나:  aicall --doctor
EOS
fi

# ---------------------------------------------------------------- 4. APK 두 개
if sh_is_shell; then
  if ask "uiautomator2 서버 APK 를 설치할까요? (화면 읽기, 권장)"; then
    info "uiautomator2 서버 설치"
    for url in "$U2_APK" "$U2_TEST_APK"; do
      sz=$(curl -fL -sS -o "$TMP/$(basename "$url")" -w '%{size_download}' "$url" || echo 0)
      if [ "${sz:-0}" -gt 100000 ]; then
        cat "$TMP/$(basename "$url")" | "$HOME/rish" -c "pm install -r -S $sz" 2>&1 | tail -1
      else
        warn "다운로드 실패: $url"
      fi
    done
    "$HBIN/rishx" "nohup am instrument -w -r -e debug false -e port 9008 -e class com.github.uiautomator.stub.Stub com.github.uiautomator.test/androidx.test.runner.AndroidJUnitRunner >/dev/null 2>&1 &" >/dev/null 2>&1
    sleep 3
    [ "$(curl -s -m 3 http://127.0.0.1:9008/ping)" = "pong" ] && ok "u2 서버 실행 중 (port 9008)" \
      || warn "u2 기동 실패 — Termux 재시작 후 다시 시도 (aicall 은 느린 폴백으로도 동작)"
  fi

  if ask "ADBKeyboard APK 를 설치할까요? (한국어 타이핑에 필요)"; then
    info "ADBKeyboard 설치"
    sz=$(curl -fL -sS -o "$TMP/ADBKeyboard.apk" -w '%{size_download}' "$ADBKB_APK" || echo 0)
    got=""
    command -v sha256sum >/dev/null 2>&1 && got=$(sha256sum "$TMP/ADBKeyboard.apk" 2>/dev/null | awk '{print $1}')
    if [ "${sz:-0}" -gt 5000 ] && { [ -z "$got" ] || [ "$got" = "$ADBKB_SHA256" ]; }; then
      cat "$TMP/ADBKeyboard.apk" | "$HOME/rish" -c "pm install -r -S $sz" 2>&1 | tail -1
    elif [ -n "$got" ] && [ "$got" != "$ADBKB_SHA256" ]; then
      warn "ADBKeyboard 체크섬 불일치 — 설치를 건너뜁니다"
    else
      warn "ADBKeyboard 다운로드 실패"
    fi
  fi

  cur_dialer="$("$HBIN/rishx" 'cmd role get-role-holders android.app.role.DIALER' 2>/dev/null | tr -d '\r')"
  if ! printf '%s' "$cur_dialer" | grep -q "com.samsung.android.dialer"; then
    warn "기본 통화앱이 삼성 통화가 아닙니다 (현재: ${cur_dialer:-알 수 없음})"
    if ask "삼성 통화를 기본으로 바꾸고 SamsungInCallUI 를 켤까요? (텍스트 통화 필요)"; then
      "$BINDIR/aicall" --fix-dialer
    fi
  else
    ok "기본 통화앱 = 삼성 통화"
  fi
else
  warn "셸이 없어 APK 설치/통화앱 변경 단계를 건너뜁니다"
fi

# ---------------------------------------------------------------- 5. 자동 시작
if ! grep -qs "aicall autostart" "$HOME/.bashrc" 2>/dev/null; then
  {
    echo ''
    echo '# aicall autostart'
    echo "\"$DEST/bin/aicall-server\" start >/dev/null 2>&1"
  } >> "$HOME/.bashrc"
  ok "~/.bashrc 에 자동 시작 추가"
else
  ok "자동 시작 이미 설정됨"
fi
info "watchdog (서버 감시)"
if command -v crontab >/dev/null 2>&1; then
  if crontab -l 2>/dev/null | grep -q "aicall-watchdog"; then
    ok "crontab 에 watchdog 이미 등록됨"
  else
    ( crontab -l 2>/dev/null; echo "*/5 * * * * $HBIN/aicall-watchdog >/dev/null 2>&1" ) | crontab - 2>/dev/null \
      && ok "crontab: 5분마다 watchdog 실행" \
      || warn "crontab 등록 실패 — 수동으로: */5 * * * * $HBIN/aicall-watchdog"
  fi
  pgrep -f crond >/dev/null 2>&1 || warn "crond 가 실행 중이 아닙니다: pkg install termux-services && sv-enable crond"
else
  warn "crontab 이 없습니다 — watchdog 은 수동 실행: $HBIN/aicall-watchdog"
  echo "     5분마다 자동 실행: pkg install cronie termux-services → sv-enable crond → crontab -e"
fi

"$BINDIR/aicall-server" start >/dev/null 2>&1 || true

# ---------------------------------------------------------------- 마무리
cat <<'EOS'

설치 끝. 남은 설정은 딱 두 가지입니다.

1) 텍스트 통화 켜기 (삼성 통화 앱)
   통화 앱 → 우상단 ⋮ → 설정 → 통화 설정 → "텍스트 통화" → 사용 중 / 언어: 한국어
   (통화 중에는 인콜 화면의 ★ '통화 어시스트' → '텍스트 통화' 로 전환됩니다)

2) 앱 열기
   Chrome 주소창에  http://127.0.0.1:8765
   → ⋮ → "홈 화면에 추가" 하면 'AI 전화' 앱 아이콘이 생깁니다.

점검:  aicall --doctor
통화:  aicall "안부를 물어봐" 01012345678
EOS
