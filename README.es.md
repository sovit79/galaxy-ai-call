# aicall para Termux — llamadas con IA, sin root

**Toca «Llamada de texto» y la llamada se convierte en IA — Galaxy.**

Escribe una instrucción, da un número y tu Galaxy marca. Al conectar, el teléfono cambia solo a
**Llamada de texto** de Samsung (Bixby Text Call): la otra persona oye una voz, lo que dice aparece
como texto en pantalla y un LLM responde turno a turno. Sin root, sin VoIP, sin Twilio: tu SIM y tu
número.

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-CN.md)

## Instalación (una línea)

```bash
curl -fsSL https://raw.githubusercontent.com/sovit79/galaxy-ai-call/main/install.sh | bash
```

Instala en `~/.local/share/aicall`, enlaza `aicall` / `aicall-server` en `$PREFIX/bin`, pide una clave
de API y, si aceptas, instala los dos APK necesarios (servidor uiautomator2, ADBKeyboard) y cambia el
teléfono predeterminado a Samsung.

Abre **http://127.0.0.1:8765** en Chrome → ⋮ → *Añadir a pantalla de inicio*.

## Requisitos

- Samsung Galaxy con **Llamada de texto** (`Ajustes de llamada → Llamada de texto → En uso`)
- Termux (`python3`, `curl`), Shizuku (`rish`) para marcar y pulsar sin root
- APK del servidor uiautomator2 (opcional) y ADBKeyboard (para escribir coreano)
- Cualquier API compatible con OpenAI (por defecto: Alibaba Model Studio Token Plan)

## Uso

```bash
aicall "pregunta cómo está y despídete" 01012345678
aicall --probe 01012345678   # solo marca y cambia a Llamada de texto
aicall --doctor              # comprobación del entorno
```

## Límites

- **La voz es la TTS de Samsung, no la del modelo.** Sin root ninguna app puede tocar el audio de la
  llamada; el LLM solo escribe texto. Para poner la voz de Qwen en una llamada real hace falta un APK
  CallCompanion (Android 14).
- El interlocutor oye primero el aviso de Llamada de texto. 2–4 s por turno.
- No lo uses para spam, telemarketing ni suplantación.

MIT — [LICENSE](LICENSE)
