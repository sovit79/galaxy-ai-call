# 설치 세부 (Termux + Galaxy)

`install.sh` 가 대부분을 처리하지만, 막히는 지점만 따로 정리합니다.

## 1. Shizuku — 루트 없이 셸 권한 얻기

이 앱은 발신(`am start -a CALL`)과 탭(`input tap`)을 **shell UID** 로 실행합니다. 그 통로가 Shizuku 입니다.

1. Play 스토어 또는 https://shizuku.rikka.app 에서 **Shizuku** 설치.
2. 개발자 옵션 → **무선 디버깅** 켜기 → Shizuku 앱 → *무선 디버깅으로 시작* → 승인.
3. Shizuku 앱 → **셸에서 Shizuku 사용** → 안내에 따라 `rish` 와 `rish_shizuku.dex` 를 `~` 에 생성.
4. Termux 에서 확인:

```bash
~/rish -c 'id'      # uid=2000(shell) 이 나와야 한다
```

`rish` 가 없으면 이 앱은 아무것도 하지 못합니다. `aicall --doctor` 가 이 항목을 먼저 검사합니다.

## 2. 화면 읽기 — uiautomator2 서버 (선택이지만 강력 권장)

텍스트 통화 화면의 자막과 입력창은 접근성 트리로만 읽을 수 있습니다. 두 가지 경로가 있습니다.

| 방법 | 속도 | 준비 |
|---|---|---|
| uiautomator2 서버 (APK + instrumentation) | 30~300 ms | 설치 스크립트가 APK 2개 설치 후 `am instrument` 로 기동 |
| `uiautomator dump` 폴백 | 2~3 초 | 추가 설치 없음. 일부 기기(예: One UI 8+)에서는 덤프가 파일을 만들지 않아 실패할 수 있음 |

수동으로 u2 를 살리려면:

```bash
~/bin/rishx "nohup am instrument -w -r -e debug false -e port 9008 \
  -e class com.github.uiautomator.stub.Stub \
  com.github.uiautomator.test/androidx.test.runner.AndroidJUnitRunner >/dev/null 2>&1 &"
curl -s http://127.0.0.1:9008/ping      # pong
```

재부팅하면 죽습니다. `aicall-server` 는 살아 있지만 u2 는 별도라서, `aicall --doctor` 로 확인하고
필요할 때 위 명령을 다시 실행하세요(설치 스크립트가 `~/.bashrc` 자동 시작에 넣지는 않습니다).

## 3. 한국어 입력 — ADBKeyboard

`input text` 는 한글을 조용히 버립니다. 그래서 ADBKeyboard 로 잠깐 IME 를 바꿔 브로드캐스트로 넣습니다.

- 설치: https://github.com/senzhk/ADBKeyBoard (APK). Play Protect 가 막으면 설치 검사 잠시 해제.
- `aicall` 이 IME 를 직접 전환/복구합니다(`ime enable|set`). 원래 키보드는 `~/.config/aicall/ime_backup`
  에 저장했다가 되돌립니다.
- 한글 키보드가 아닌 상태에서 전송이 실패하면 `aicall --doctor` 로 ADBKeyboard 설치 여부를 확인하세요.

## 4. 텍스트 통화 켜기 (가장 중요)

삼성 통화 앱 → 우상단 ⋮ → **설정** → **통화 설정** →

- **텍스트 통화** → `사용 중` / 언어: 한국어 / 음성: 음성 1
- 통화 중에는 인콜 화면의 **★ 통화 어시스트** → **텍스트 통화** 버튼으로 전환한다(발신 통화도 가능).

텍스트 통화는 상대에게 먼저 "안녕하세요. 텍스트 통화를 통해 말씀하신 내용을 텍스트로 변환하고,
응답해 드릴게요" 라고 알립니다.

## 5. 기본 통화앱이 삼성 통화가 아닐 때

일부 통신사 모델은 기본 통화앱이 통신사 앱(예: LG U+ 익시오 `com.lguplus.aicallagent`)이고,
삼성 인콜 UI 는 `enabled=0` 으로 꺼져 있습니다. 그러면 인콜 화면에 '텍스트 통화' 버튼이 아예 없습니다.

```bash
aicall --fix-dialer
```

이 명령은 다음을 실행합니다.

```bash
pm enable com.samsung.android.incallui
pm enable com.samsung.android.dialer
cmd role remove-role-holder android.app.role.DIALER <통신사 앱>
cmd role add-role-holder android.app.role.DIALER com.samsung.android.dialer
```

- 통화 스크리닝 역할(`CALL_SCREENING`)은 건드리지 않으므로 스팸 차단은 그대로 동작합니다.
- 되돌리기: `cmd role add-role-holder android.app.role.DIALER <통신사 앱>` + `pm disable com.samsung.android.incallui`.

## 6. 앱(웹) 띄우기

```bash
aicall-server start        # http://127.0.0.1:8765
aicall-server status|log
```

Chrome 에서 주소를 열고 ⋮ → **홈 화면에 추가**. 매니페스트와 서비스 워커가 있어서 독립 창으로 뜹니다.
Termux 를 열면 `~/.bashrc` 가 서버를 자동으로 켭니다(설치 스크립트가 한 줄 추가).

## 7. 점검

```bash
aicall --doctor
```

확인 항목: API 키 / rish / CALL_PHONE / 기본 통화앱 / SamsungInCallUI 활성 / Bixby 텍스트통화 설치 /
ADBKeyboard / u2 서버. 실패 항목마다 고치는 방법을 함께 출력합니다.
