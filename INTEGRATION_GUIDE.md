# JARVIS Integration Guide

Using JARVIS as a library. Requires Python 3.9+. Run from the repo root,
or `pip install .` to install the modules and the `jarvis` entry point.

> Note: a `VoiceOutput` wraps a single pyttsx3 engine, which is
> process-wide state — create one agent/executor per process, not per
> request/thread. For headless embedding, pass any object with a
> `speak(text)` method as the voice output (see Example 5).

## Example 1: Basic agent (interactive loop)

```python
from agent import VoiceAgent

agent = VoiceAgent(name="Assistant", use_voice=False)  # text mode
agent.start()  # blocks until the user says goodbye / Ctrl-C / EOF
```

In text mode no TTS engine is initialised unless `enable_tts=True`
(or `--tts` on the CLI); replies are printed to the console.

## Example 1b: One-shot, no loop (`handle_message`)

`handle_message()` runs a single utterance through recognition, parameter
extraction, execution and output, and returns a structured result — handy
for chatbots, scripts and tests:

```python
from agent import VoiceAgent

agent = VoiceAgent(use_voice=False)

result = agent.handle_message("what is 6 * 7")
# {'input': 'what is 6 * 7', 'intent': 'math', 'confidence': 1.0,
#  'parameters': {'expression': '6*7'}, 'success': True}

result = agent.handle_message("qwertyuiop")
# {'intent': 'unknown', ..., 'success': False}
```

It never raises: errors are logged, spoken to the user, and reported as
`success=False`. Special commands report `intent` `"help"` /
`"reminders"`.

The same path is available from the shell:

```bash
python agent.py --once "what is 6 * 7"   # prints the reply, exits 0
python agent.py --once "nonsense"        # exits 1 when not understood
```

`--once` uses text input and no TTS unless `--tts` is passed.

## Example 2: Recognise intents without the loop

```python
from nlp_engine import IntentRecognizer

recognizer = IntentRecognizer()
intent, confidence, entities = recognizer.recognize_intent("what time is it")
print(intent, confidence, entities)
# -> time 1.0 {...entity dict...}

params = recognizer.extract_parameters("search for python tutorials", "search")
print(params)  # -> {'query': 'python tutorials'}
```

One best intent is returned per utterance (confidence + specificity +
earliest-match tie-breaks); there is no multi-intent splitting.

## Example 3: Custom command with a handler

```python
from agent import VoiceAgent

agent = VoiceAgent(use_voice=False)

def tell_system_info(intent_config, parameters=None):
    agent.voice_output.speak("Custom handler ran!")

agent.add_custom_command(
    intent_name="system_info",
    keywords=["system info", "computer info"],
    responses=["Here's your system information"],
    action="get_system_info",   # arbitrary name: the handler does the work
    handler=tell_system_info,
)
agent.start()
```

`add_custom_command` is per-agent-instance: it never mutates the global
`config.COMMANDS`, and other agent instances are unaffected. Invalid
arguments (empty keywords/responses/action, non-callable handler)
raise `ValueError`.

## Example 4: Custom action handlers by subclassing

```python
from agent import VoiceAgent
from action_executor import ActionExecutor

class MyExecutor(ActionExecutor):
    def execute(self, intent_name, parameters=None):
        if intent_name == "system_info":
            self.voice_output.speak("Custom executor handled this!")
            return True
        return super().execute(intent_name, parameters)

agent = VoiceAgent(use_voice=False)
# Share the agent's command table so commands registered on the agent
# are visible to the replacement executor.
agent.action_executor = MyExecutor(agent.voice_output, commands=agent.commands)
agent.add_custom_command(
    intent_name="system_info",
    keywords=["system info"],
    responses=["Here's your system information"],
    action="system_info",
)
agent.start()
```

`execute()` returns `True` only when the action actually completed;
handlers may return `False` to signal failure (stats/logs only count
successes). See `example4_advanced.py` for a runnable version.

## Example 5: Headless embedding with a stub voice output

No microphone, TTS, or event loop — just recogniser + executor:

```python
from nlp_engine import IntentRecognizer
from action_executor import ActionExecutor

class PrintOutput:
    def speak(self, text):
        print("JARVIS:", text)

recognizer = IntentRecognizer()
executor = ActionExecutor(PrintOutput())

for text in ["what time is it", "remind me to buy milk", "show me my reminders"]:
    intent, confidence, _ = recognizer.recognize_intent(text)
    params = recognizer.extract_parameters(text, intent) if intent else {}
    ok = executor.execute(intent, params) if intent else False
    print(f"  -> intent={intent} params={params} ok={ok}")
```

Weather and web-search actions perform real network/browser calls;
everything else runs locally.

## Configuration

Intents/keywords/responses live in `config.COMMANDS` (`config.py`).
Each `IntentRecognizer`/`ActionExecutor`/`VoiceAgent` deep-copies that
table at construction, so runtime changes (e.g. `add_custom_command`)
stay local to the instance. To hand-roll a table, pass it explicitly:
`IntentRecognizer(commands=my_table)` / `ActionExecutor(out, commands=my_table)`
(shared ownership — mutations are visible to whoever holds the same dict).
