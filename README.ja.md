![Galaxy AI Call](assets/banner.png)

# Galaxy AI Call

**「텍스트 통화」を押すと通話が AI に変わる魔法 — Galaxy.**

指示文と電話番号を入れるだけで Galaxy が発信します。つながると Samsung の**テキスト通話**
(Bixby Text Call)に自動で切り替わり、相手の音声は画面にテキストで、AI の返答は音声で相手に
届きます。root も VoIP も Twilio も不要 — 自分の SIM と自分の番号のまま。

![license](https://img.shields.io/badge/license-MIT-35e08a)
![root](https://img.shields.io/badge/root-not%20required-35e08a)
![platform](https://img.shields.io/badge/platform-Termux%20%2B%20Galaxy-0b0f14)
![model](https://img.shields.io/badge/model-any%20OpenAI--compatible-0b0f14)

| アプリ(ホーム画面 PWA) | 通話中(テキスト通話) |
|---|---|
| ![app](assets/app.jpg) | ![call](assets/call.jpg) |

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md)

## 機能

- **指示文 → 実際の発信**: 一行の指示と番号だけで、自分の SIM から発信。
- **Samsung テキスト通話ブリッジ**: 相手の音声は画面の字幕に、返答は音声で相手に。root・VoIP 不要。
- **話し方の制御**: タメ口 / 敬語 / 自動(指示文から推定)。タメ口なら相手が敬語でも維持。
- **最初の一言**: 発信は用件を先に、着信は「どういったご用件ですか?」と聞く。
- **着信にも応答**: 監視を入れておき、着信時にテキスト通話を押すだけ。通話後に3行の要約。
- **アプリ(ホーム画面 PWA)**: 指示文・番号・話し方、リアルタイムログ、履歴タップで再利用、自動保存、サーバー状態表示。
- **UI 5言語**(韓/英/日/中/西、システム言語に追従)、アプリ内のモデル設定と接続テスト。
- **通話言語** `--lang ko|en|ja|zh|es`、発信・着信どちらの通話も要約を `~/.aicall/inbox` に保存。
- **テスト**: pytest 38件 + GitHub Actions CI。

## インストール(1 行)

```bash
curl -fsSL https://raw.githubusercontent.com/sovit79/galaxy-ai-call/main/install.sh | bash
```

`~/.local/share/aicall` に展開し、`aicall` / `aicall-server` を `$PREFIX/bin` にリンクします。
API キーを 1 回聞き、必要な APK 2 つ(uiautomator2 サーバー = 画面読み取り、ADBKeyboard = 韓国語入力)と
既定の電話アプリの変更は確認してから行います。

その後 Chrome で **http://127.0.0.1:8765** → ⋮ → *ホーム画面に追加*。
指示欄・番号・ボタンだけの「Galaxy AI Call」アプリができます。

## 必要なもの

| | |
|---|---|
| 端末 | **テキスト通話**が使える Samsung Galaxy(One UI 5.1+) |
| | `通話設定 → テキスト通話 → 使用中` が条件 |
| Termux | `python3`、`curl` |
| Shizuku | root なしで発信・タップするため(`rish`) |
| 画面読み取り | uiautomator2 サーバー APK(インストーラが提案)。無いと低速フォールバック |
| 韓国語入力 | ADBKeyboard APK(`input text` はハングルを静かに捨てる) |
| モデル | OpenAI 互換なら何でも。既定は Alibaba Model Studio **Token Plan** |

## 使い方

アプリ: 指示文 + 番号 → *전화 걸기*。「AI로 다듬기」ボタンは雑な指示を通話用ブリーフ
(目的 / 聞くこと / 確定してよい範囲 / 切る条件)に書き直します。

```bash
aicall "安否を聞いて短く締めて" 01012345678
aicall --probe 01012345678      # 発信 + テキスト通話切替まで確認して終了
aicall --doctor                 # 環境チェック
aicall --dump                   # 現在の画面ノードをダンプ
aicall --lang en --tone casual "Ask how they are" 01012345678
aicall --version
```

設定は `~/.config/aicall/config.json`(`600`):

```json
{ "api_key": "sk-…", "base_url": "https://…/compatible-mode/v1", "model": "qwen3.8-flash" }
```

環境変数: `AICALL_API_KEY`, `AICALL_BASE_URL`, `AICALL_MODEL`, `AICALL_LANG`, `AICALL_U2_URL`, `AICALL_PORT`

## 仕組み

```
指示文 + 番号
   │
   ├─ Shizuku シェル   am start -a CALL -d tel:…      (CALL_PHONE は shell UID の権限)
   ├─ 通話画面         ★ 통화 어시스트 → 텍스트 통화   (Samsung テキスト通話が音声を担当)
   │      相手の音声 ─► remote_message(画面の字幕)
   │      こちらの返答 ─► local_message ─► Samsung TTS ─► 相手が音声で聞く
   └─ LLM(OpenAI 互換)が字幕を読んで次の一言を書く
```

ターン処理の要点: 字幕は単語単位で伸びるので、1.5 秒以上安定してから返答する。
吹き出しは(左右, y 位置)で識別して 1 回だけ返答する。返答は読み上げられるので 1〜2 文、45 字以内。

## テキスト通話の「あいさつ」設定

通話設定 → テキスト通話 → **あいさつ** には入力欄が 3 つあります。

1. テキスト通話で電話を受けるとき
2. 音声通話中にテキスト通話へ切り替えるとき ← **このアプリの発信が使うのはここ**
3. テキスト通話で電話をかけるとき

あいさつは相手にそのまま読み上げられるので**短く**します(長いと通話開始が遅れる)。
AI であることをあいさつに固定しておくと、プロンプトがぶれてもなりすましに見えません。

```
① 안녕하세요. KJ님의 AI 비서입니다.
② 안녕하세요. KJ님을 대신하는 AI 비서입니다.
③ 안녕하세요. KJ님의 AI 비서입니다.
```

あいさつが既に流れているので、システムプロンプト側で「最初の返答で自己紹介を繰り返さない」を
指定しています(でないとあいさつが二重になります)。

## トラブルシューティング

症状別の確認手順: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)

## 制限

- **声はモデルではなく Samsung TTS。** root なしではアプリが通話音声に触れないため、LLM は文字だけ
  書きます。実際の通話で Qwen の声を使うには Android 14 CallCompanion APK が別途必要です。
- 相手は最初にテキスト通話の案内を聞きます。つまり AI との通話であることは分かります(なりすまし不可)。
- 画面を操作する方式なので画面が点いている必要があり、1 ターン 2〜4 秒かかります。
- 複雑な交渉・金額の確定は人が確認するのが安全です。

## アンインストール

```bash
bash uninstall.sh
```

## ライセンス

MIT — [LICENSE](LICENSE)

## キーワード

`galaxy ai call` · `samsung text call` · `bixby text call` · `ai phone call` · `termux` · `shizuku`
· `android automation` · `llm voice agent` · `qwen` · `alibaba token plan` · `no root`