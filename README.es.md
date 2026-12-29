# agy-persistent

[English](README.md) | [中文](README.zh-CN.md) | [日本語](README.ja.md) | [한국어](README.ko.md) | Español

Hook `Stop` y Skill ligero y opcional de **modo Persistent** para **Google Antigravity (`agy`)**.

Impide que el agente termine antes de que pasen los comandos de verificación reales, aplicando límite de reintentos, bloqueo anti-bucle, presupuesto de tiempo y una **regla estricta contra exageraciones**. Sin dependencias externas (solo librería estándar de Python).

> **Diferencia frente a `/goal`:** `/goal` suele reenviar el mismo objetivo para evitar que el agente se detenga pronto. `agy-persistent` verifica puertas reales, eleva el estándar de completitud e impulsa mejoras y revisión de casos límite tras el primer intento (con límites de reintentos, anti-bucle, presupuesto de tiempo y honestidad estricta).
>
> A diferencia del modo Persistent integrado en Codex (bucle interno extendido en un solo turno), usa el hook oficial `Stop` de Antigravity (`decision: "continue"` / `"stop"`).

## Inicio rápido

Instala el Skill y pídeselo a `agy` en lenguaje natural, sin ejecutar comandos de Python a mano:

```bash
mkdir -p ~/.gemini/config/skills/agy-persistent
cp skills/agy-persistent/SKILL.md ~/.gemini/config/skills/agy-persistent/SKILL.md
```

Luego solo di a `agy`:
- *"Activa el modo persistent en este repo con lint y tests, presupuesto de 1 hora y sin exagerar."*
- *"Revisa el estado del modo persistent."*
- *"Desactiva el modo persistent."*

`agy` instala `.agents/hooks.json`, configura `.agents/PERSISTENT_MODE.json` y gestiona el ciclo automáticamente.

<details>
<summary>Instalación manual y referencia CLI</summary>

```bash
mkdir -p .agents/hooks
cp hooks.json .agents/hooks.json
cp hooks/persistent_stop_guard.py .agents/hooks/persistent_stop_guard.py
chmod +x .agents/hooks/persistent_stop_guard.py

python3 .agents/hooks/persistent_stop_guard.py --on "pytest -q" --lang es --max 10 --max-duration 3600
python3 .agents/hooks/persistent_stop_guard.py --status
python3 .agents/hooks/persistent_stop_guard.py --off
```

</details>

## Configuración (`.agents/PERSISTENT_MODE.json`)

| Clave | Por defecto | Descripción |
| --- | --- | --- |
| `enabled` | `true` | Activa o desactiva la guarda sin borrar el archivo |
| `verify_cmd` | `""` | Comando único de verificación (debe salir con `0`) |
| `verify_cmds` | `[]` | Lista de puertas (p. ej. lint + tests + build); todas deben salir con `0` |
| `goal` | `""` | Recordatorio opcional del objetivo en cada reintento |
| `lang` | `"en"` | Idioma de los mensajes (`"en"`, `"zh"`, `"ja"`, `"ko"` o `"es"`) |
| `max_continuations` | `10` | Máximo de reintentos según `executionNum` de Antigravity |
| `max_same_failures` | `2` | Detiene tras N fallos consecutivos idénticos |
| `max_duration_sec` | `0` | Presupuesto de tiempo real en segundos (`0` = sin límite) |
| `verify_timeout_sec` | `120` | Tiempo máximo por comando de verificación (segundos) |
| `require_no_exaggeration` | `true` | Inyecta reglas estrictas de verificación y honestidad |

## Pruebas

```bash
python3 test_guard.py
```

## Licencia

MIT
