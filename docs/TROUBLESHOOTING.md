# 문제 해결 / Troubleshooting

실제로 겪은 증상과 원인, 확인 명령만 적는다.

## 1. 앱은 열리는데 "전화 걸기"가 무반응

**먼저 이 두 줄을 본다.**

```bash
curl -s -m 4 http://127.0.0.1:8765/api/state     # {"running":false,...} 이면 서버 살아있음
tail -5 ~/.aicall/access.log                      # 앱이 서버에 붙는 흔적 (3초마다 /api/state)
```

| 결과 | 의미 | 조치 |
|---|---|---|
| `api/state` 200 + access.log에 3초마다 찍힘 | 앱↔서버 정상 | `~/.aicall/runs/*.log` 확인 — 요청은 갔는데 통화가 실패한 것 |
| `api/state` 200 + access.log에 아무것도 없음 | 화면(JS)이 죽었다 | 페이지 새로고침. 그래도 안 되면 캐시 삭제 후 재설치 |
| `api/state` 응답 없음 | 서버 다운 | Termux 열기 → `aicall-server start` |

원인 사례: 오프라인 카드 마크업이 빠진 채 JS가 `$("#retry")`를 잡으려다 예외로 죽으면, 그 아래의
`go.onclick` 등록이 실행되지 않아 **버튼이 완전히 죽는다.** 이때 화면은 멀쩡해 보이고 서버 상태 칩도
"● 확인 중"에서 멈춘다. UI를 고칠 때는 항상 `node --check`로 인라인 스크립트 문법을 확인하고,
DOM 참조는 `if (el)`로 감싼다.

## 2. 로그에 `[기기 명령 타임아웃]` 또는 `[RISH-DEAD]`

Shizuku 셸(`rish`)이 죽었거나 명령이 멈춘 것이다. `dumpsys telephony.registry` 같은 명령은
통화 연결/종료 순간에 간혹 수십 초 멈춘다.

```bash
aicall --doctor
~/bin/rishx 'id'            # uid=2000(shell) 이 나와야 정상
```

- `rishd`가 멈췄으면: `pkill -f rishd.py && rm -f ~/.rishd.sock` → 다음 호출이 새로 띄운다.
- aicall은 모든 명령을 기기 쪽 `timeout`으로 감싸고, 타임아웃 시 데몬을 재기동한다.
- Shizuku 앱이 죽었으면 다시 실행 → "무선 디버깅으로 시작".

## 3. 통화는 걸리는데 텍스트 통화로 안 넘어간다

1. 기본 통화앱이 삼성 통화인가: `cmd role get-role-holders android.app.role.DIALER`
   → 아니면 `aicall --fix-dialer`
2. `com.samsung.android.incallui` 가 enabled=1 인가
3. 통화 설정 → 텍스트 통화 → **사용 중** 인가
4. 화면이 켜져 있는가 — 통화 중 근접센서로 꺼지면 탭이 안 들어간다
5. `aicall --probe <번호>` 로 전환 단계만 확인

## 4. 앱이 "● 서버 끊김"

서버는 Termux 안에서만 돈다(127.0.0.1:8765). Termux를 열면 `~/.bashrc`가 자동으로 켜고,
설치 때 등록한 `~/bin/aicall-watchdog`(5분 cron)이 죽었는지 보고 살린다. cron은 `cronie` +
`sv-enable crond`가 있어야 돈다. 수동 확인: `crontab -l | grep aicall-watchdog`.

```bash
aicall-server status | start | stop | restart | log
```

## 5. 통화 중 자막이 두 번 답한다 / 말이 겹친다

자막은 단어 단위로 늘어난다. aicall은 1.5초 이상 안정된 뒤에 답하고 말풍선은 (좌/우, y)로 한 번만
답한다. 프롬프트도 "같은 말 반복 금지"를 걸고 있다. 그래도 겹치면 `--max-turns`를 줄이고
`상대 음성 듣기` 옵션이 켜져 있는지 확인한다.

## 6. 상대가 "누구세요"라고 계속 묻는다

삼성 인사말(통화 설정 → 텍스트 통화 → 인사말)에 AI 신분이 들어 있는지 확인한다.
인사말이 비어 있으면 매번 프롬프트에 의존하게 된다.