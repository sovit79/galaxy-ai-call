![Galaxy AI Call](assets/banner.png)

# Galaxy AI Call

**Toca «Llamada de texto» y la llamada se convierte en IA — Galaxy.**

Escribe una instrucción, da un número y tu Galaxy marca. Al conectar, el teléfono cambia solo a
**Llamada de texto** de Samsung (Bixby Text Call): la otra persona oye una voz, lo que dice aparece
como texto en pantalla y un LLM responde turno a turno. Sin root, sin VoIP, sin Twilio: tu SIM y tu
número.

![license](https://img.shields.io/badge/license-MIT-35e08a)
![root](https://img.shields.io/badge/root-not%20required-35e08a)
![platform](https://img.shields.io/badge/platform-Termux%20%2B%20Galaxy-0b0f14)
![model](https://img.shields.io/badge/model-any%20OpenAI--compatible-0b0f14)

| La app (PWA en pantalla de inicio) | Durante la llamada (Llamada de texto) |
|---|---|
| ![app](assets/app.jpg) | ![call](assets/call.jpg) |

[English](README.md) · [한국어](README.ko.md) · [日本語](README.ja.md) · [简体中文](README.zh-CN.md)

## Funciones

- **Instrucción → llamada real**: una línea y un número; marca desde tu propia SIM.
- **Puente con Llamada de texto de Samsung**: la voz del interlocutor se vuelve subtítulos y tu respuesta se lee en voz alta. Sin root ni VoIP.
- **Control de registro**: informal / formal / automático (según la instrucción).
- **Primera frase**: al llamar, expone el motivo; al recibir, pregunta «¿por qué llama?».
- **También contesta entrantes**: activa el vigilante, toca Llamada de texto y recibe un resumen de 3 líneas.
- **App (PWA)**: instrucción, número, registro, transcripción en vivo, historial reutilizable, guardado automático.
- **Interfaz en 5 idiomas** (ko/en/ja/zh/es, sigue el idioma del sistema), ajustes del modelo y prueba de conexión en la app.
- **Idioma de la llamada** `--lang ko|en|ja|zh|es`; las llamadas salientes y entrantes dejan resumen en `~/.aicall/inbox`.
- **Pruebas**: 38 tests de pytest + CI con GitHub Actions.

## Instalación (una línea)

```bash
curl -fsSL https://raw.githubusercontent.com/sovit79/galaxy-ai-call/main/install.sh | bash
```

Instala en `~/.local/share/aicall`, enlaza `aicall` / `aicall-server` en `$PREFIX/bin`, pide una clave
de API y, si aceptas, instala los dos APK necesarios (servidor uiautomator2 para leer la pantalla,
ADBKeyboard para escribir coreano) y cambia el teléfono predeterminado a Samsung.

Después abre **http://127.0.0.1:8765** en Chrome → ⋮ → *Añadir a pantalla de inicio*.

## Requisitos

| | |
|---|---|
| Móvil | Samsung Galaxy con **Llamada de texto** (One UI 5.1+) |
| | `Ajustes de llamada → Llamada de texto → En uso` |
| Termux | `python3`, `curl` |
| Shizuku | para marcar y pulsar sin root (`rish`) |
| Leer pantalla | APK del servidor uiautomator2 (opcional; sin él, modo lento) |
| Escribir coreano | APK ADBKeyboard (`input text` descarta el hangul en silencio) |
| Modelo | cualquiera compatible con OpenAI. Por defecto Alibaba Model Studio **Token Plan** |

## Uso

App: instrucción + número → *전화 걸기*. El botón «AI로 다듬기» reescribe una instrucción vaga en un
briefing de llamada (objetivo / qué preguntar / qué se puede confirmar / cuándo colgar).

```bash
aicall "pregunta cómo está y despídete" 01012345678
aicall --probe 01012345678      # solo marca y cambia a Llamada de texto, luego cuelga
aicall --doctor                 # comprobación del entorno
aicall --dump                   # volcar los nodos de la pantalla actual
aicall --lang en --tone casual "Ask how they are" 01012345678
aicall --version
```

Configuración en `~/.config/aicall/config.json` (`600`):

```json
{ "api_key": "sk-…", "base_url": "https://…/compatible-mode/v1", "model": "qwen3.8-flash" }
```

Variables: `AICALL_API_KEY`, `AICALL_BASE_URL`, `AICALL_MODEL`, `AICALL_LANG`, `AICALL_U2_URL`, `AICALL_PORT`

## Cómo funciona

```
instrucción + número
   │
   ├─ shell de Shizuku   am start -a CALL -d tel:…   (CALL_PHONE viene del UID shell)
   ├─ pantalla de llamada ★ 통화 어시스트 → 텍스트 통화 (Samsung se encarga del audio)
   │      voz del interlocutor ─► remote_message (subtítulo en pantalla)
   │      nuestra respuesta    ─► local_message ─► TTS de Samsung ─► lo oye la otra persona
   └─ LLM (compatible OpenAI) lee los subtítulos y escribe la siguiente frase
```

Detalles del bucle: el subtítulo crece palabra a palabra, así que se espera ~1,5 s de estabilidad
antes de responder; cada burbuja se responde una sola vez (lado + posición y); las respuestas son de
una o dos frases cortas porque se leen en voz alta.

## Ajuste del saludo de Llamada de texto

Ajustes de llamada → Llamada de texto → **Saludo** tiene tres campos:

1. Al recibir una llamada en modo texto
2. Al pasar de llamada de voz a llamada de texto ← **el que usa esta app al marcar**
3. Al llamar en modo texto

El saludo se lee tal cual a la otra persona, así que debe ser **corto** (si es largo, la llamada tarda
en arrancar). Fijar «AI» en el saludo evita que parezca suplantación aunque el prompt varíe.

```
① 안녕하세요. KJ님의 AI 비서입니다.
② 안녕하세요. KJ님을 대신하는 AI 비서입니다.
③ 안녕하세요. KJ님의 AI 비서입니다.
```

Como el saludo ya se reprodujo, el prompt del sistema indica «no repitas la presentación en la
primera respuesta» (si no, se saluda dos veces).

## Solución de problemas

Comprobaciones por síntoma: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)

## Límites

- **La voz es la TTS de Samsung, no la del modelo.** Sin root ninguna app puede tocar el audio de la
  llamada; el LLM solo escribe texto. Para poner la voz de Qwen en una llamada real hace falta un APK
  CallCompanion (Android 14).
- El interlocutor oye primero el aviso de Llamada de texto: sabe que habla con una IA (no sirve para
  suplantar).
- Se controla la pantalla, así que debe estar encendida; 2–4 s por turno.
- Para negociaciones o importes, que lo confirme una persona.

## Desinstalar

```bash
bash uninstall.sh
```

## Licencia

MIT — [LICENSE](LICENSE)

## Palabras clave

`galaxy ai call` · `samsung text call` · `bixby text call` · `ai phone call` · `termux` · `shizuku`
· `android automation` · `llm voice agent` · `qwen` · `alibaba token plan` · `no root`