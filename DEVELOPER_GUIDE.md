# JARVIS Developer Guide

## Layout

| Module | Responsibility |
|--------|----------------|
| `agent.py` | `VoiceAgent` loop, CLI (`jarvis` entry point), `add_custom_command()` |
| `nlp_engine.py` | `IntentRecognizer`: keyword scoring, entity + parameter extraction |
| `action_executor.py` | `ActionExecutor`: intent → action dispatch, reminders, apps, web, weather |
| `voice_io.py` | `VoiceInput` (mic + Google STT) and `VoiceOutput` (pyttsx3, optional/disablable) |
| `config.py` | Default intent table (`COMMANDS`), confidence threshold, speech settings |
| `setup_wizard.py` | Interactive install/test wizard (not packaging — see `pyproject.toml`) |
| `example*.py` | Runnable demos (1 voice, 2 text, 3 custom commands, 4 custom executor) |

Installed package = the five runtime modules above (`[tool.setuptools]`
in `pyproject.toml`). Tests, examples, and the wizard stay repo-only.

## Setup & tests

```bash
python -m venv venv && source venv/bin/activate
pip install .            # or: pip install -r requirements.txt
python -m unittest test_agent
```

The test suite needs only the standard library (optional
SpeechRecognition/pyttsx3 imports are guarded in `voice_io.py`;
`requests` is imported lazily by the weather handler). CI
(`.github/workflows/daily-ci.yml`) runs tests + example smoke tests +
`pip install . && jarvis --help` on push/PR and daily on a schedule.

## Adding a command

Easiest (per-instance, no global mutation):

```python
agent.add_custom_command(
    intent_name="system_info",
    keywords=["system info", "computer info"],
    responses=["Here's your system information"],
    action="respond",            # built-in action, or any name with handler=
    handler=my_handler,          # optional: handler(intent_config, parameters)
)
```

Or register a named action on the executor for reuse across intents:

```python
agent.action_executor.register_action_handler("get_system_info", my_handler)
agent.action_executor.register_custom_handler("system_info", my_handler)  # per-intent
```

Handlers return `True`/`False`; `execute()` only counts/logs success on
`True`. Built-in handlers format `responses` with `{data}` (except
`respond`/`exit`, which speak responses verbatim, and `tell_joke`,
which speaks a random joke and ignores the template).

Editing the *default* intents means editing `config.COMMANDS` in
`config.py` — every new recognizer/executor/agent deep-copies it, so
runtime registrations never leak between instances.

## Behaviour notes (learned the hard way — see DAILY_LOG.md)

- Intent scoring: confidence → specificity → earliest match position.
  Avoid one-word keywords that appear in unrelated sentences
  (bare `today`/`start` were removed for hijacking other intents).
- Parameter extraction uses longest-trigger matching
  (`nlp_engine.IntentRecognizer._extract_after_trigger`).
- Reminders are in-memory only and never fire on a schedule.
- Voice mode sends microphone audio to Google's speech API; weather
  queries go to wttr.in (location by public IP); web search opens
  Google in the user's browser. Text-mode processing is local except
  for those two actions. Recognised speech is logged at INFO —
  run with `--log-level WARNING` if that matters to you.

## Daily improvement streak

Work proceeds in one tested, committed, pushed batch per day.
`DAILY_LOG.md` is the day-wise, timestamped record and backlog —
update it in the same commit as each change.
