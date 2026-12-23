![Galaxy AI Call](assets/banner.png)

# Galaxy AI Call

**Tap “Text Call” and the call becomes an AI — Galaxy.**

Type an instruction, give a number, and your Galaxy dials it. When the call connects, the phone
switches itself into Samsung **Text Call** (Bixby Text Call): the other side hears a voice, what they
say appears on screen as text, and an LLM answers turn by turn speaks voice out. No root, no VoIP, no Twilio — your
own SIM and your own number.

![license](https://img.shields.io/badge/license-MIT-35e08a)
![root](https://img.shields.io/badge/root-not%20required-35e08a)
![platform](https://img.shields.io/badge/platform-Termux%20%2B%20Galaxy-0b0f14)
![model](https://img.shields.io/badge/model-any%20OpenAI--compatible-0b0f14)

| The app (home-screen PWA) | During the call (Samsung Text Call) |
|---|---|
| ![app](assets/app.jpg) | ![call](assets/call.jpg) |

[한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md)

**Landing page:** [features, install steps, and pricing comparison](https://sovit79.github.io/galaxy-ai-call/?utm_source=github&utm_medium=organic&utm_campaign=galaxy-ai-call&utm_content=readme_galaxy_v1) in one page.

## Features

- **Prompt → real call**: one line of instruction, one number; the phone dials your own SIM.
- **Samsung Text Call bridge**: the caller's speech becomes on-screen text, your reply is spoken back —
  no root, no VoIP, no cloud telephony.
- **Tone control**: 반말 / 존댓말 / auto (from the prompt). Casual stays casual even if the other side is polite.
- **Opening line rules**: outgoing calls state the purpose first; incoming calls ask “what are you calling about?”.
- **AI polish**: rewrites a vague prompt into a call brief (purpose / questions / what may be confirmed / when to stop).
- **Answers incoming calls** too: turn on the watcher, tap Text Call when it rings, get a 3-line summary afterwards (`~/.aicall/inbox`).
- **App** (home-screen PWA): prompt + number + tone, live transcript, recent calls, tap an entry to reuse it,
  prompt/number auto-saved, server-status chip, offline card.
- **5 UI languages** (ko/en/ja/zh/es, follows the system language) and 5 README translations.
- **Settings in the app**: model, base URL and API key editable from the PWA, with a one-tap connection test.
- **Call language** (`--lang ko|en|ja|zh|es`): the prompt, brief and summary follow the chosen language.
- **Every call gets a summary**: outgoing and incoming transcripts are summarised into `~/.aicall/inbox`, and the full transcript is viewable in the app.
- **Hardened local server**: Host/Origin checks, strict input validation, rid allow-list, log rotation.
- **Self-healing**: `~/.bashrc` autostart, shipped watchdog (`bin/aicall-watchdog`) + crontab entry, hung-shell recovery, access log.
- **Tested**: 38 unit/HTTP tests and a GitHub Actions CI workflow.

## Install (one line)

```bash
curl -fsSL https://raw.githubusercontent.com/sovit79/galaxy-ai-call/main/install.sh | bash
```

The script installs to `~/.local/share/aicall`, links `aicall` / `aicall-server` into `$PREFIX/bin`,
asks for one API key, and optionally installs the two APKs it needs (uiautomator2 server,
ADBKeyboard) and switches the default dialer to Samsung.

Then open **http://127.0.0.1:8765** in Chrome → ⋮ → *Add to Home screen*. You get an “AI 전화” app
icon: a prompt box, a number, one button.

## What you need

| | |
|---|---|
| Phone | Samsung Galaxy with **Text Call** (One UI 5.1+, Korean/English etc.) |
| | `통화 설정 → 텍스트 통화 → 사용 중` must be ON |
| Termux | any recent Play/F-Droid build, `python3`, `curl` |
| Shizuku | to run shell commands without root (`rish`). Used to dial and to tap |
| Screen reading | uiautomator2 server APK (installer offers it); slower fallback without it |
| Korean typing | ADBKeyboard APK (installer offers it) — `input text` silently drops Hangul |
| Model | any OpenAI-compatible endpoint. Default: Alibaba Model Studio **Token Plan** |

## How the server stays up

The web app talks to a server inside Termux, so a button *inside the app* cannot start it (there is
nothing to serve the page from). Three layers handle it instead:

1. Opening Termux runs `aicall-server start` via `~/.bashrc` (added by the installer).
2. The installer copies `bin/aicall-watchdog` to `~/bin` and (when `crontab` exists) adds
   `*/5 * * * * ~/bin/aicall-watchdog` to the Termux crontab. It restarts the server if it died and
   stays silent while healthy. Cron needs the `cronie` package and a running `crond`
   (`pkg install termux-services && sv-enable crond`).
3. The PWA shell is cached, so opening it while the server is down shows a
   “서버가 꺼져 있습니다 / server is off” card with **Termux 열기** and **다시 확인** buttons.

```bash
aicall-server start|stop|restart|status|log
```

## Use

App: prompt + number → *전화 걸기*. “AI로 다듬기” rewrites your rough prompt into a call brief
(goal / what to ask / what may be confirmed / when to hang up) before dialing.

CLI:

```bash
aicall "안부를 물어보고 짧게 마무리해" 01012345678
aicall --probe 01012345678      # dial + switch to Text Call, then hang up (no talking)
aicall --doctor                 # environment check
aicall --dump                   # dump current screen nodes
aicall --incoming               # watch for incoming calls and answer them as Text Call
aicall --max-turns 6 --model qwen3.8-flash "…" 010…
aicall --tone casual --lang en "Ask how they are" 01012345678
aicall --version
```

Config lives in `~/.config/aicall/config.json` (`600`):

```json
{ "api_key": "sk-…", "base_url": "https://…/compatible-mode/v1", "model": "qwen3.8-flash", "lang": "ko" }
```

The same three fields are editable from the app's **Model settings** card (the key is write-only and
shown masked). Optional keys: `lang`, `owner_name`, `temperature`.

Env overrides: `AICALL_API_KEY`, `AICALL_BASE_URL`, `AICALL_MODEL`, `AICALL_LANG`, `AICALL_U2_URL`, `AICALL_PORT`.

## Security & privacy

- The server binds `127.0.0.1` only and rejects requests whose `Host` or `Origin` is not the local
  app origin (HTTP 403) — another web page open on the phone cannot dial or read transcripts.
- POST bodies must be `application/json` and at most 64 KB; log ids are allow-listed against path traversal.
- The API key lives in `~/.config/aicall/config.json` (mode `600`); the app only ever receives a masked hint.
- Transcripts, summaries and logs stay on the phone in `~/.aicall/`. Outbound traffic goes only to the
  LLM endpoint you configure (plus the APK downloads during install).

## How it works

```
instruction + number
   │
   ├─ Shizuku shell  am start -a CALL -d tel:…        (CALL_PHONE comes from the shell UID)
   ├─ in-call screen  ★ 통화 어시스트 → 텍스트 통화     (Samsung Text Call takes over the media path)
   │      caller speech ─► remote_message (text on screen)
   │      our reply     ─► local_message  ─► Samsung TTS ─► caller hears a voice
   └─ LLM (OpenAI-compatible) reads the transcript, writes the next line
```

Turn loop details that matter: the caption grows word by word, so the agent waits ~1.5 s for it to
settle before answering; each bubble is answered once (keyed by side + y position); replies are one
or two short sentences, because they are spoken aloud.

## Opening line

- **Outgoing**: the AI states its purpose first ("Hey, it's me — how have you been?"), never opens with
  "go ahead, speak".
- **Incoming** (answered as Text Call): right after the greeting it asks **"what are you calling about?"**
- The incoming watcher only reacts to calls that actually **rang** — it no longer interferes with calls you place.

## Tone (반말 / 존댓말)

Replies follow the prompt's register, and the register is now explicit:

```bash
aicall --tone casual "친구처럼 안부 물어봐" 010...

aicall --tone auto     # (default) casual if the prompt says 친구/반말/편하게, else polite
aicall --tone polite
```

With `casual` the model is told to keep 반말 even if the other side speaks politely, and never to
switch mid-call. The app exposes the same choice as a 말투 selector next to the turn count, and it
applies to incoming-call answering too.

## Text Call greeting (「인사말」)

Call settings → Text call → **Greeting** has three separate fields:

1. when you answer a call as text call
2. when you switch a voice call to text call ← **what this app uses when it dials**
3. when you place a text call

The greeting is read aloud to the other side, so keep it **short** — a long greeting just delays the
conversation. Pinning “AI assistant” into the greeting means the call still identifies itself even if
the LLM prompt drifts.

```
① 안녕하세요. KJ님의 AI 비서입니다.
② 안녕하세요. KJ님을 대신하는 AI 비서입니다.
③ 안녕하세요. KJ님의 AI 비서입니다.
```

Because the greeting already played, the system prompt tells the model not to introduce itself again
in its first reply.

## Troubleshooting

| Symptom | Look at |
|---|---|
| App shows ● 서버 끊김 | `aicall-server status`, then open Termux (server auto-starts) |
| App ● 서버 연결됨 but the call button does nothing | `~/.aicall/access.log` (is the PWA reaching the server?) and `~/.aicall/runs/*.log` |
| Log says `[기기 명령 타임아웃]` / `[RISH-DEAD]` | Shizuku died or `rish` is stuck: `aicall --doctor`, restart Shizuku |
| Call connects but never switches to text call | dialer role (`aicall --fix-dialer`), Text call toggle, `aicall --probe <num>` |

Details and known traps: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Setup details

See [docs/SETUP.md](docs/SETUP.md) for Shizuku/rish, the uiautomator2 server, ADBKeyboard, the
dialer role change, and the Text Call toggle. Known limits: [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

## Limitations (read this)

- **The voice is Samsung's TTS, not the model's.** Without root an app cannot touch the call audio
  stream, so the LLM writes text and Samsung speaks it. A Qwen/ElevenLabs voice inside a real call
  needs an Android 14 CallCompanion APK — not what this repo does.
- The caller hears the Text Call announcement first (“안녕하세요. 텍스트 통화를 통해…”).
- Phone-side UI automation: screen must be on, latency ~2–4 s per turn.
- Don’t use it for spam, telemarketing or impersonation. It answers as an AI assistant when asked.

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest -q        # parser/transcript logic + live HTTP contract tests
```

CI runs pytest, pyflakes and `bash -n` on every push (`.github/workflows/ci.yml`).

## Uninstall

```bash
bash uninstall.sh          # or: curl -fsSL …/uninstall.sh | bash
```

## Keywords

`galaxy ai call` · `samsung text call` · `bixby text call` · `ai phone call` · `termux` · `shizuku`
· `android automation` · `llm voice agent` · `qwen` · `alibaba token plan` · `uiautomator2` ·
`no root` · `call automation` · `korean`

## License

MIT — see [LICENSE](LICENSE).


---

## ☕ 후원 (Solana)

```
7ezFFRe8fvEPPFySXcgUZoh9sHWN7De7gDCEVceVgDGm
```

SOL·USDC·USDT 모두 이 주소 하나로 받는다 (SPL 네트워크). **SPL 외 네트워크로 보내면 회수 불가**이며, 이 주소와 다른 주소를 요구하는 사람은 전부 사기다. 유료 애는 스토어 구매가 가장 좋은 후원, 코인은 그 다음이다.
