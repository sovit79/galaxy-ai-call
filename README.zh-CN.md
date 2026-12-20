![Galaxy AI Call](assets/banner.png)

# Galaxy AI Call

**点一下「文本通话」,通话就变成 AI — Galaxy。**

输入一句指令和一个号码,Galaxy 就会自己拨号。接通后自动切换到三星**文本通话**
(Bixby Text Call):对方的语音以文字显示在屏幕上,AI 的回复由语音读给对方。不需要 root、
不需要 VoIP、不需要 Twilio —— 用你自己的 SIM 卡和号码。

![license](https://img.shields.io/badge/license-MIT-35e08a)
![root](https://img.shields.io/badge/root-not%20required-35e08a)
![platform](https://img.shields.io/badge/platform-Termux%20%2B%20Galaxy-0b0f14)
![model](https://img.shields.io/badge/model-any%20OpenAI--compatible-0b0f14)

| 应用(主屏幕 PWA) | 通话中(文本通话) |
|---|---|
| ![app](assets/app.jpg) | ![call](assets/call.jpg) |

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Español](README.es.md)

## 功能

- **指令 → 真实拨号**:一行指令加一个号码,用自己的 SIM 卡拨出。
- **三星文本通话桥接**:对方语音变成屏幕字幕,回复以语音读出。无需 root、无需 VoIP。
- **语气控制**:平语 / 敬语 / 自动(从指令推断)。选平语时对方用敬语也保持不变。
- **开场白规则**:外拨先说自己的来意;来电则问「请问有什么事?」。
- **来电也能应答**:开启监视,来电时点一下文本通话;结束后留下三行摘要。
- **应用(主屏幕 PWA)**:指令、号码、语气、实时日志、点击历史复用、自动保存、服务器状态。
- **界面 5 种语言**(韩/英/日/中/西,跟随系统语言),应用内模型设置与连接测试。
- **通话语言** `--lang ko|en|ja|zh|es`;去电和来电的通话都会在 `~/.aicall/inbox` 生成摘要。
- **测试**:38 个 pytest 测试 + GitHub Actions CI。

## 安装(一行)

```bash
curl -fsSL https://raw.githubusercontent.com/sovit79/galaxy-ai-call/main/install.sh | bash
```

脚本把文件装到 `~/.local/share/aicall`,把 `aicall` / `aicall-server` 链接到 `$PREFIX/bin`,
询问一次 API 密钥,并按需安装两个 APK(uiautomator2 服务端 = 读取屏幕、ADBKeyboard = 韩文输入)
以及把默认电话应用切换为三星。

然后在 Chrome 打开 **http://127.0.0.1:8765** → ⋮ → *添加到主屏幕*,
就得到一个只有指令框、号码和按钮的「Galaxy AI Call」应用。

## 需要

| | |
|---|---|
| 手机 | 支持**文本通话**的三星 Galaxy(One UI 5.1+) |
| | `通话设置 → 文本通话 → 使用中` |
| Termux | `python3`、`curl` |
| Shizuku | 无需 root 即可拨号和点击(`rish`) |
| 读取屏幕 | uiautomator2 服务端 APK(安装脚本会询问);没有则用较慢的备用方案 |
| 韩文输入 | ADBKeyboard APK(`input text` 会静默丢弃韩文) |
| 模型 | 任意 OpenAI 兼容接口,默认 Alibaba Model Studio **Token Plan** |

## 用法

应用:指令 + 号码 → *전화 걸기*。「AI로 다듬기」按钮会把粗糙的指令改写成通话简报
(目的 / 要问什么 / 可以确认的范围 / 何时挂断)。

```bash
aicall "问候一下他最近怎么样,简短结束" 01012345678
aicall --probe 01012345678      # 只拨号并切换到文本通话,然后挂断
aicall --doctor                 # 环境检查
aicall --dump                   # 打印当前界面节点
aicall --lang en --tone casual "Ask how they are" 01012345678
aicall --version
```

配置在 `~/.config/aicall/config.json`(`600`):

```json
{ "api_key": "sk-…", "base_url": "https://…/compatible-mode/v1", "model": "qwen3.8-flash" }
```

环境变量:`AICALL_API_KEY`、`AICALL_BASE_URL`、`AICALL_MODEL`、`AICALL_LANG`、`AICALL_U2_URL`、`AICALL_PORT`

## 工作原理

```
指令 + 号码
   │
   ├─ Shizuku shell   am start -a CALL -d tel:…      (CALL_PHONE 来自 shell UID)
   ├─ 通话界面        ★ 통화 어시스트 → 文本通话      (三星文本通话接管语音通道)
   │      对方语音 ─► remote_message(屏幕字幕)
   │      我方回复 ─► local_message ─► 三星 TTS ─► 对方听到语音
   └─ LLM(OpenAI 兼容)读取字幕并写下下一句
```

轮次处理的要点:字幕是逐词增长的,所以等 1.5 秒以上稳定后再回复;每条气泡按(左右, y 位置)只回一次;
回复会被朗读,所以控制在 1~2 句、45 字以内。

## 「文本通话」的问候语设置

通话设置 → 文本通话 → **问候语** 有三个输入框。

1. 用文本通话接电话时
2. 语音通话中切换到文本通话时 ← **本应用的拨号使用这一项**
3. 用文本通话外拨时

问候语会被直接朗读给对方,所以要**短**(太长会拖慢通话开始)。
把「AI」身份固定在问候语里,即使提示词有偏差也不会被当成冒充他人。

```
① 안녕하세요. KJ님의 AI 비서입니다.
② 안녕하세요. KJ님을 대신하는 AI 비서입니다.
③ 안녕하세요. KJ님의 AI 비서입니다.
```

因为问候语已经播过,系统提示词里写明「第一次回复不要再自我介绍」(否则会重复两次)。

## 故障排查

按症状的检查步骤: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)

## 限制

- **声音是三星 TTS,不是模型本身。** 没有 root 应用无法接触通话音频,LLM 只负责写字。
  想在真实通话里用 Qwen 的声音,需要另外做 Android 14 CallCompanion APK。
- 对方会先听到文本通话的说明,所以知道正在和 AI 通话(无法冒充他人)。
- 通过操作界面实现,屏幕必须亮着,每轮 2~4 秒。
- 复杂的协商、金额确认最好由人核对。

## 卸载

```bash
bash uninstall.sh
```

## 许可证

MIT — [LICENSE](LICENSE)

## 关键词

`galaxy ai call` · `samsung text call` · `bixby text call` · `ai phone call` · `termux` · `shizuku`
· `android automation` · `llm voice agent` · `qwen` · `alibaba token plan` · `no root`