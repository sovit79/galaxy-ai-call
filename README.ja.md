# aicall for Termux — root なしで AI が電話をかける

**「テキスト通話」を押すと通話が AI に変わる魔法 — Galaxy。**

指示文と電話番号を入れるだけで Galaxy が発信します。つながると Samsung の**テキスト通話**
(Bixby Text Call)に自動で切り替わり、相手の音声は画面にテキストで、AI の返答は音声で相手に
届きます。root も VoIP も Twilio も不要 — 自分の SIM と自分の番号のまま。

[English](README.md) · [한국어](README.ko.md) · [简体中文](README.zh-CN.md) · [Español](README.es.md)

## インストール(1 行)

```bash
curl -fsSL https://raw.githubusercontent.com/sovit79/galaxy-ai-call/main/install.sh | bash
```

`~/.local/share/aicall` に展開し、`aicall` / `aicall-server` を `$PREFIX/bin` にリンクします。
API キーを 1 回聞き、必要な APK 2 つ(uiautomator2 サーバー、ADBKeyboard)と既定の電話アプリの
変更は確認してから行います。

その後 Chrome で **http://127.0.0.1:8765** → ⋮ → *ホーム画面に追加*。指示欄・番号・ボタンだけの
「AI 전화」アプリができます。

## 必要なもの

- Samsung Galaxy で **テキスト通話** が使えること(`通話設定 → テキスト通話 → 使用中`)
- Termux(`python3`, `curl`)、Shizuku(`rish` — root なしで発信・タップするため)
- 画面読み取り用 uiautomator2 サーバー APK(任意・無いと低速フォールバック)
- 韓国語入力用 ADBKeyboard APK
- OpenAI 互換 API(既定: Alibaba Model Studio Token Plan)

## 使い方

```bash
aicall "安否を聞いて短く締めて" 01012345678
aicall --probe 01012345678   # 発信 + テキスト通話切替まで確認して終了
aicall --doctor              # 環境チェック
```

アプリの「AI로 다듬기」ボタンは、雑な指示を通話用ブリーフ(目的 / 聞くこと / 確定してよい範囲 /
切る条件)に整えます。

## 仕組み

Shizuku シェルで発信 → 通話画面の ★ → テキスト通話に切替 → 相手の音声は `remote_message`
として画面に、こちらの返答は `local_message` として Samsung TTS が読み上げ → LLM が次の一言を書く。

## 制限

- **声はモデルではなく Samsung TTS**。root なしではアプリが通話音声に触れないため、LLM は文字だけ
  書きます。実際の通話で Qwen の声を使うには Android 14 CallCompanion APK が別途必要です。
- 相手には最初にテキスト通話の案内が流れます。1 ターン 2〜4 秒。
- スパム・なりすまし目的では使わないでください。

MIT ライセンス。[LICENSE](LICENSE)
