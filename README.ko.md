![Galaxy AI Call](assets/banner.png)

# Galaxy AI Call

**텍스트 통화를 누르면 AI로 바뀌는 마법 — 갤럭시.**

지시문 한 줄과 번호만 넣으면 갤럭시가 직접 전화를 겁니다. 통화가 붙으면 삼성 **텍스트 통화**로
자동 전환되고, 상대가 하는 말은 화면에 자막으로, AI의 답변은 상대에게 음성으로 전달됩니다. 루트,
VoIP, Twilio 없이 내 SIM과 내 번호 그대로.

![license](https://img.shields.io/badge/license-MIT-35e08a)
![root](https://img.shields.io/badge/root-not%20required-35e08a)
![platform](https://img.shields.io/badge/platform-Termux%20%2B%20Galaxy-0b0f14)

| 앱(홈 화면 PWA) | 통화 중(삼성 텍스트 통화) |
|---|---|
| ![app](assets/app.jpg) | ![call](assets/call.jpg) |

[English](README.md) · [日本語](README.ja.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md)

**랜딩 페이지:** [기능·설치 방법·가격 비교](https://sovit79.github.io/galaxy-ai-call/?utm_source=github&utm_medium=organic&utm_campaign=galaxy-ai-call&utm_content=readme_galaxy_v1)를 한 페이지에서 볼 수 있습니다.

## 기능

- **지시문 → 실제 통화**: 한 줄 지시와 번호만 넣으면 내 SIM으로 직접 겁니다.
- **삼성 텍스트 통화 브리지**: 상대 음성은 화면 자막으로, 내 답변은 상대에게 음성으로. 루트·VoIP·클라우드 전화 불필요.
- **말투 제어**: 반말 / 존댓말 / 자동(지시문에서 추론). 반말이면 상대가 존댓말을 써도 유지.
- **첫 마디 규칙**: 발신은 내 용건을 먼저, 수신은 "어떤 일로 전화하셨어요?"로 용건을 묻는다.
- **AI로 다듬기**: 거친 지시를 통화 브리프(목적/물어볼 것/확정 가능 범위/끊는 조건)로 재작성.
- **받은 전화 응대**: 감시를 켜두고 벨이 울리면 '텍스트 통화'만 누르면 AI가 응대하고, 끝나면 3줄 요약(`~/.aicall/inbox`).
- **앱(홈 화면 PWA)**: 지시문·번호·말투, 실시간 로그, 최근 기록(탭해서 재사용), 지시문/번호 자동 저장, 서버 상태 칩, 오프라인 카드.
- **UI 5개 언어**(한/영/일/중/스, 시스템 언어 자동)와 README 5개 언어.
- **앱 설정 화면**: 모델·Base URL·API 키를 PWA에서 바꾸고 원터치로 연결 테스트.
- **통화 언어**(`--lang ko|en|ja|zh|es`): 지시문·브리프·요약이 고른 언어를 따릅니다.
- **모든 통화 요약**: 발신·수신 통화 기록을 모두 `~/.aicall/inbox`에 요약하고 앱에서 전체 기록을 펼쳐 봅니다.
- **로컬 서버 강화**: Host/Origin 검증, 엄격한 입력 검증, rid 화이트리스트, 로그 회전.
- **자동 복구**: `~/.bashrc` 자동 시작, `bin/aicall-watchdog`(설치 때 crontab 등록), 셸 멈춤 복구, 접근 로그.
- **테스트**: 단위/HTTP 테스트 38개 + GitHub Actions CI.

## 설치 (한 줄)

```bash
curl -fsSL https://raw.githubusercontent.com/sovit79/galaxy-ai-call/main/install.sh | bash
```

설치 스크립트가 `~/.local/share/aicall` 에 파일을 넣고 `aicall` / `aicall-server` 를 `$PREFIX/bin`
에 연결합니다. API 키를 한 번 묻고, 필요한 APK 두 개(uiautomator2 서버, ADBKeyboard)와
기본 통화앱 변경은 물어보고 진행합니다.

그다음 Chrome에서 **http://127.0.0.1:8765** → ⋮ → *홈 화면에 추가*. 프롬프트칸 + 번호 + 버튼 하나짜리
'AI 전화' 앱 아이콘이 생깁니다.

## 필요한 것

| | |
|---|---|
| 폰 | **텍스트 통화**가 되는 삼성 갤럭시 (One UI 5.1+) |
| | `통화 설정 → 텍스트 통화 → 사용 중` 이어야 합니다 |
| Termux | 최근 빌드 + `python3`, `curl` |
| Shizuku | 루트 없이 셸 명령(발신·탭)을 쓰기 위해 필요 (`rish`) |
| 화면 읽기 | uiautomator2 서버 APK (설치 때 물어봄). 없으면 느린 폴백 |
| 한글 입력 | ADBKeyboard APK (설치 때 물어봄). `input text` 는 한글을 조용히 버립니다 |
| 모델 | OpenAI 호환 아무거나. 기본값은 Alibaba Model Studio **Token Plan** |

## 서버는 어떻게 켜지나

앱(웹 페이지)은 Termux 안의 서버에 붙기 때문에, **서버가 꺼져 있으면 앱 안에서 켤 수는 없습니다**
(페이지를 받아올 곳이 없음). 대신 세 겹으로 자동화해 뒀습니다.

1. Termux를 열면 `~/.bashrc` 가 `aicall-server start` 를 실행 (설치 때 자동 추가)
2. 설치 때 `bin/aicall-watchdog`을 `~/bin`에 복사하고 `crontab`이 있으면
   `*/5 * * * * ~/bin/aicall-watchdog` 한 줄을 등록합니다. 죽어 있으면 다시 켜고, 살아 있으면 조용합니다.
   (Termux cron은 `pkg install cronie termux-services` → `sv-enable crond` 필요)
3. 앱에 캐시된 셸이 떠 있어서, 서버가 죽은 상태에서 열면 "서버가 꺼져 있습니다" 카드와
   **Termux 열기** / **다시 확인** 버튼이 나옴

```bash
aicall-server start|stop|restart|status|log
```

## 쓰는 법

앱: 지시문 + 번호 → *전화 걸기*. "AI로 다듬기"를 누르면 거친 지시가 통화용 브리프
(목적 / 물어볼 것 / 확정 가능 범위 / 끊는 조건)로 정리되고, 그걸 손봐서 걸 수 있습니다.

CLI:

```bash
aicall "안부를 물어보고 짧게 마무리해" 01012345678
aicall --probe 01012345678      # 발신 + 텍스트통화 전환까지만 확인하고 끊기
aicall --doctor                 # 환경 점검
aicall --dump                   # 지금 화면 노드 덤프
aicall --incoming               # 받은 전화를 텍스트 통화로 받아 AI 응대
aicall --max-turns 6 --model qwen3.8-flash "…" 010…
aicall --tone casual --lang en "Ask how they are" 01012345678
aicall --version
```

설정은 `~/.config/aicall/config.json` (`600`):

```json
{ "api_key": "sk-…", "base_url": "https://…/compatible-mode/v1", "model": "qwen3.8-flash", "lang": "ko" }
```

앱의 **모델 설정** 카드에서 같은 세 값(모델·Base URL·API 키)을 바꾸고 연결을 테스트할 수 있습니다
(키는 저장만 되고 화면에는 마스킹된 힌트만 보입니다). 선택 키: `lang`, `owner_name`, `temperature`.

환경변수로 덮어쓸 수 있습니다: `AICALL_API_KEY`, `AICALL_BASE_URL`, `AICALL_MODEL`, `AICALL_LANG`,
`AICALL_U2_URL`, `AICALL_PORT`.

## 보안·개인정보

- 서버는 `127.0.0.1`에만 바인드하고, `Host`/`Origin`이 로컬 앱 주소가 아니면 403으로 막습니다.
  폰 브라우저에서 연 다른 웹페이지가 전화를 걸거나 통화 기록을 읽을 수 없습니다.
- POST 본문은 `application/json`·64KB 이하만 받고, 로그 id는 경로 탈출을 막도록 화이트리스트로 검증합니다.
- API 키는 `~/.config/aicall/config.json`(권한 600)에 있고 앱에는 마스킹된 힌트만 내려갑니다.
- 통화 기록·요약·로그는 폰의 `~/.aicall/`에 남습니다. 밖으로 나가는 트래픽은 사용자가 설정한 LLM
  엔드포인트(과 설치 시 APK 다운로드)뿐입니다.

## 동작 원리

```
지시문 + 번호
   │
   ├─ Shizuku shell  am start -a CALL -d tel:…       (CALL_PHONE 은 shell UID 권한)
   ├─ 인콜 화면 ★ 통화 어시스트 → 텍스트 통화          (삼성 텍스트통화가 통화 오디오를 맡음)
   │      상대 음성 ─► remote_message (화면 자막)
   │      내 답변   ─► local_message  ─► 삼성 TTS ─► 상대가 음성으로 들음
   └─ LLM(OpenAI 호환)이 자막을 읽고 다음 말을 쓴다
```

턴 처리에서 중요한 것: 자막은 단어 단위로 늘어나므로 1.5초 이상 안정된 뒤에 답합니다. 말풍선은
(좌/우, y위치)로 식별해 한 번만 답합니다. 답변은 소리로 읽히므로 한두 문장, 45자 이내로 짧게 씁니다.

## 첫 마디 규칙

- **내가 건 전화**(발신): AI가 먼저 용건을 말한다. "어, 나야. 요즘 어떻게 지내?" 처럼 인사+목적 한 문장.
  '말씀하세요' 같은 촉구로 시작하지 않는다.
- **받은 전화**(수신, 텍스트 통화로 받았을 때): 인사말(여보세요?) 뒤 바로 **"어떤 일로 전화하셨어요?"** 로 용건을 묻는다.
- 수신 감시는 **벨이 울린 수신에만** 반응한다. 내가 건 통화에 끼어들지 않는다.

## 말투(반말/존댓말)

답변 말투가 프롬프트를 따르도록 명시했다. 지시문에 '친구처럼/반말/편하게'가 있으면 반말, '존댓말/정중히'면
존댓말로 자동 판정한다. 반말로 정해지면 **상대가 존댓말을 써도 중간에 바꾸지 않는다.**

```bash
aicall --tone casual "친구처럼 안부 물어봐" 010...
aicall --tone auto    # 기본값, 지시문에서 추론
aicall --tone polite
```

앱에도 최대 턴 옆에 말투 선택(자동/존댓말/반말)이 있고, 받은 전화 응대에도 같이 적용된다.

## 텍스트 통화 인사말

통화 설정 → 텍스트 통화 → **인사말** 에 입력칸이 3개 있다.

1. 텍스트 통화로 전화를 받을 때
2. 음성통화 중 텍스트 통화로 전환할 때 ← **이 앱이 발신할 때 쓰는 칸**
3. 텍스트 통화로 전화를 걸 때

인사말은 상대에게 그대로 읽히므로 **짧게**. 길면 통화 시작만 늦어진다. AI라는 사실을 인사말에
박아두면 프롬프트가 흔들려도 사칭으로 보이지 않는다.

```
① 안녕하세요. KJ님의 AI 비서입니다.
② 안녕하세요. KJ님을 대신하는 AI 비서입니다.
③ 안녕하세요. KJ님의 AI 비서입니다.
```

인사말이 이미 나가므로 시스템 프롬프트가 "첫 답변에서 자기소개 반복 금지"를 걸고 있다.

## 문제가 생기면

| 증상 | 확인 |
|---|---|
| 앱에 ● 서버 끊김 | `aicall-server status` → Termux 열기(자동 시작) |
| ● 서버 연결됨인데 전화 걸기가 무반응 | `~/.aicall/access.log`(앱이 서버에 닿는지), `~/.aicall/runs/*.log` |
| 로그에 `[기기 명령 타임아웃]` / `[RISH-DEAD]` | Shizuku 종료/멈춤 → `aicall --doctor`, Shizuku 재시작 |
| 통화는 되는데 텍스트 통화로 안 넘어감 | `aicall --fix-dialer`, 텍스트 통화 토글, `aicall --probe 번호` |

자세한 함정은 [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## 설치 세부

Shizuku/rish, uiautomator2 서버, ADBKeyboard, 통화앱 역할 변경, 텍스트 통화 켜는 방법은
[docs/SETUP.md](docs/SETUP.md). 알려진 한계는 [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## 한계 (중요)

- **목소리는 모델이 아니라 삼성 TTS입니다.** 루트 없이는 앱이 통화 오디오 스트림을 잡을 수 없어서,
  LLM은 글자만 쓰고 삼성이 그걸 읽습니다. 실제 통화에 Qwen 목소리를 넣으려면 Android 14
  CallCompanion APK가 따로 필요합니다 — 이 저장소가 하는 일이 아닙니다.
- 상대는 첫머리에 텍스트 통화 안내("안녕하세요. 텍스트 통화를 통해…")를 듣습니다.
- 폰 화면을 조작하는 방식이라 화면이 켜져 있어야 하고, 턴당 2~4초 걸립니다.
- 스팸·텔레마케팅·사칭에 쓰지 마세요. 물으면 AI 비서라고 밝힙니다.

## 테스트

```bash
pip install -r requirements-dev.txt
python -m pytest -q        # 파서/대화 추적 로직 + 실제 HTTP 계약 테스트
```

푸시할 때마다 GitHub Actions가 pytest, pyflakes, `bash -n`을 돌립니다(`.github/workflows/ci.yml`).

## 제거

```bash
bash uninstall.sh          # 또는: curl -fsSL …/uninstall.sh | bash
```

## 검색어

`갤럭시 AI 전화` · `삼성 텍스트 통화` · `빅스비 텍스트 콜` · `AI 전화` · `Termux` · `Shizuku`
· `안드로이드 자동화` · `LLM 음성 에이전트` · `Qwen` · `알리바바 토큰 플랜` · `루트 없이` · `통화 자동화`

## 라이선스

MIT — [LICENSE](LICENSE).
