# aicall for Termux — 无需 root，让 AI 自己打电话

**点一下“文本通话”，通话就变成 AI — Galaxy。**

输入一句指令和一个号码，Galaxy 就会自己拨号。接通后自动切换到三星**文本通话**
(Bixby Text Call):对方的语音以文字显示在屏幕上,AI 的回复由语音读给对方。不需要 root、
不需要 VoIP、不需要 Twilio —— 用你自己的 SIM 卡和号码。

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [Español](README.es.md)

## 安装(一行)

```bash
curl -fsSL https://raw.githubusercontent.com/sovit79/galaxy-ai-call/main/install.sh | bash
```

脚本把文件装到 `~/.local/share/aicall`,把 `aicall` / `aicall-server` 链接到 `$PREFIX/bin`,
询问一次 API 密钥,并按需安装两个 APK(uiautomator2 服务端、ADBKeyboard)以及把默认电话应用
切换为三星。

然后在 Chrome 打开 **http://127.0.0.1:8765** → ⋮ → *添加到主屏幕*。得到一个只有指令框、
号码和按钮的「AI 전화」应用图标。

## 需要

- 支持**文本通话**的三星 Galaxy(`通话设置 → 文本通话 → 使用中`)
- Termux(`python3`、`curl`)、Shizuku(`rish`,用于拨号和点击)
- 读取界面:uiautomator2 服务端 APK(可选,缺省时用较慢的备用方案)
- 韩文输入:ADBKeyboard APK(`input text` 会静默丢弃韩文)
- 任意 OpenAI 兼容接口(默认 Alibaba Model Studio Token Plan)

## 用法

```bash
aicall "问候一下他最近怎么样,简短结束" 01012345678
aicall --probe 01012345678   # 只拨号并切换到文本通话,然后挂断
aicall --doctor              # 环境检查
```

应用里的「AI로 다듬기」按钮会把粗糙的指令改写成通话简报(目的 / 要问什么 / 可以确认的范围 /
何时挂断)。

## 限制

- **声音来自三星 TTS,不是模型本身。** 没有 root,应用无法接触通话音频流,LLM 只负责写字。
  想在真实通话里用 Qwen 的声音,需要另外做一个 Android 14 CallCompanion APK。
- 对方会先听到文本通话的提示语。每轮 2~4 秒。
- 请勿用于骚扰、推销或冒充他人。

MIT 许可。[LICENSE](LICENSE)
