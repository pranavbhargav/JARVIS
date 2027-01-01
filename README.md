# 🤖 JARVIS — Voice Agent with NLP

[![Tests](https://github.com/pranavbhargav/JARVIS/actions/workflows/daily-ci.yml/badge.svg)](https://github.com/pranavbhargav/JARVIS/actions/workflows/daily-ci.yml)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/downloads/)
[![Tested on](https://img.shields.io/badge/tested%20on-3.9%20%7C%203.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-informational.svg)](#installation)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A Python voice assistant that turns spoken or typed commands into actions: it
recognises intent, extracts parameters (app name, reminder text, search query,
city), and replies through text-to-speech or the console.

**How the understanding works:** intent recognition is **deterministic and
rule-based** — keyword/phrase matching with word-boundary checks, a
token-overlap and fuzzy string-similarity scorer, plus tie-breaking by phrase
specificity and match position. There is no trained model, no model download
and no API key: the same input always produces the same intent, which makes the
behaviour easy to reason about, test and debug. Voice input/output are optional
layers on top and degrade to text mode automatically.

### At a glance

| | |
|---|---|
| **Intent categories** | 14 (greeting, thanks, joke, time, date, weather, math, reminders, delete reminder, open app, web search, goodbye, …) |
| **Test suite** | 99 unit tests, stdlib `unittest`, runs in < 1 s |
| **Runtime deps** | `SpeechRecognition`, `pyttsx3`, `requests` — all optional except `requests` |
| **Works without hardware** | Yes — `--text-mode` never touches a microphone or TTS engine |
| **Packaging** | `pip install .` → `jarvis` console command |

### Contents

[Features](#features) · [Architecture](#architecture) · [Installation](#installation) ·
[Quick Start](#quick-start) · [Supported Commands](#supported-commands) ·
[Usage Examples](#usage-examples) · [API Reference](#api-reference) ·
[Troubleshooting](#troubleshooting) · [Privacy & Data Flow](#privacy--data-flow)

## Features

✨ **Voice Recognition** - Captures and transcribes voice commands (optional, with PyAudio)
🧠 **NLP Engine** - Intelligent intent recognition and parameter extraction
🎤 **Text-to-Speech** - Natural voice responses (optional, with espeak)
⚡ **13 Intent Categories** - greeting, time, date, weather, math, reminders (set/show/clear), apps, web search, jokes, thanks, goodbye (one best intent per utterance)
🎯 **Extensible Architecture** - `add_custom_command()` with optional custom handlers, per agent instance
📋 **Reminder System** - Set, show, and clear reminders (in-memory; they don't fire on a schedule)
🌐 **Web Integration** - Search the web, get weather information
💬 **Text-Only Mode** - Console-only mode that never initializes microphone or TTS (`--text-mode`; add `--tts` to hear replies)
🔄 **Graceful Degradation** - Auto-fallback to text mode when microphone/PyAudio is missing
☁️ **Headless-Friendly** - Text mode runs in cloud/CI environments without audio hardware (voice mode needs a mic + internet)

## Architecture

```
┌─────────────────────────────────────────────────────┐
│           JARVIS Voice Agent                        │
├─────────────────────────────────────────────────────┤
│  Input: Voice (Microphone) / Text (Console)         │
│     ↓                                                │
│  Voice I/O Layer (voice_io.py)                      │
│     ↓                                                │
│  NLP Engine (nlp_engine.py)                         │
│     ├─ Intent Recognition                           │
│     ├─ Entity Extraction                            │
│     └─ Parameter Extraction                         │
│     ↓                                                │
│  Action Executor (action_executor.py)               │
│     ├─ Time/Date                                    │
│     ├─ Weather Information                          │
│     ├─ Application Launcher                         │
│     ├─ Web Search                                   │
│     ├─ Reminders                                    │
│     └─ Custom Actions                               │
│     ↓                                                │
│  Output: Speech + Console Feedback                  │
└─────────────────────────────────────────────────────┘
```

## Project Structure

```
JARVIS/
├── agent.py                 # Main agent orchestrator
├── config.py                # Configuration and commands
├── nlp_engine.py           # NLP and intent recognition
├── voice_io.py             # Voice input/output handling
├── action_executor.py      # Action execution logic
├── storage.py              # Optional reminder persistence (atomic JSON)
├── pyproject.toml          # Packaging (pip install . / `jarvis` command)
├── requirements.txt        # Runtime dependencies
├── setup_wizard.py         # Interactive setup wizard (optional)
├── test_agent.py           # Unit tests (63): python -m unittest test_agent
├── DAILY_LOG.md            # Day-wise improvement log with timestamps
├── README.md / QUICKSTART.md / DEVELOPER_GUIDE.md / INTEGRATION_GUIDE.md
├── example1_basic_voice.py # Basic voice mode example
├── example2_text_mode.py   # Text mode example
├── example3_custom_commands.py # Custom commands example
└── example4_advanced.py    # Advanced usage example
```

## Installation

### Prerequisites
- Python 3.9 or higher (see `pyproject.toml`)
- Microphone (for voice mode)
- Internet connection (for weather, web search, Google Speech Recognition)
- Optional: Text-to-speech libraries (for voice output)

### Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/pranavbhargav/JARVIS.git
   cd JARVIS
   ```

2. **Create virtual environment (optional but recommended)**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install the package** (provides the `jarvis` command)
   ```bash
   pip install .
   # …or, without installing, just the runtime dependencies:
   pip install -r requirements.txt
   ```

4. **Install optional voice support** (for voice output/input)
   ```bash
   # On Ubuntu/Debian (system libraries first)
   sudo apt-get install espeak portaudio19-dev

   # Then the PyAudio extra (microphone input; needs the system libs above)
   pip install ".[voice]"
   ```
   An interactive alternative to steps 1–4 is the setup wizard:
   `python setup_wizard.py`.

**Note**: The agent works in text-only mode even if text-to-speech or microphone is unavailable. This is useful for cloud environments and testing.

## Quick Start

For a short guide, see [QUICKSTART.md](QUICKSTART.md). Extending JARVIS:
[DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md). Using it as a library:
[INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md).

### Text Mode (Recommended for First Run)
```bash
python agent.py --text-mode
```
Perfect for testing without a microphone or audio hardware.

### Voice Mode (Auto-fallback to Text)
```bash
python agent.py
```
Attempts voice mode, automatically switches to text mode if microphone/PyAudio unavailable.

### Run Examples
```bash
# Text mode demo
python example2_text_mode.py

# With custom commands
python example3_custom_commands.py
```

### One-Shot Mode (scripting)
```bash
python agent.py --once "what is 6 * 7"   # prints the reply, exits 0
python agent.py --once "asdfgh"          # exits 1 when not understood
python agent.py --version                # prints the version
```
Programmatically, `agent.handle_message("…")` returns
`{'input', 'intent', 'confidence', 'parameters', 'success'}` and never
raises. See [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md).

### Run the Tests
```bash
python -m unittest test_agent -v   # 99 tests, no network or audio needed
ruff check .                       # lint (pip install ruff)
```
The suite covers intent recognition and tie-breaking, parameter extraction
(reminder text, search query, weather city, app names), reminder lifecycle (delete-by-number and persistence included),
custom commands and handler isolation, weather failure paths, arithmetic
evaluation and its safety guards, the CLI/one-shot entry points, the configured
agent name, log privacy, reminder persistence, and the weather path with and
without the optional `requests` package installed. CI runs the same commands daily
(`.github/workflows/daily-ci.yml`) on Python 3.9–3.13.

## Sample Session

```text
$ python agent.py --text-mode
🤖 JARVIS Voice Assistant Started
Mode: Text 📝

You: what time is it
JARVIS: The current time is 18:04

You: remind me to call mom at 5pm
JARVIS: Reminder set: call mom at 5pm

You: show me my reminders
JARVIS: You have 1 reminder:
  1. call mom at 5pm

You: what is 12 * 7
JARVIS: The answer is 84.

You: what's the weather in New Delhi?
JARVIS: The weather information is New Delhi: ☀️ +21°C
```

## Supported Commands

### 1. **Greeting**
- Keywords: `hello`, `hi`, `hey`, `greetings`
- Examples:
  - "Hello"
  - "Hi there"

### 2. **Time**
- Keywords: `time`, `what time`, `current time`, `tell me time`
- Examples:
  - "What time is it?"
  - "Tell me the time"

### 3. **Date**
- Keywords: `date`, `what date`, `what is the date`, `current date`, `today's date`
- Examples:
  - "What's today's date?"
  - "What is the date today?"

### 4. **Weather**
- Keywords: `weather`, `how is weather`, `temperature`
- Examples:
  - "What's the weather?" (uses your approximate location from IP)
  - "Tell me the weather"
  - "What's the weather in New Delhi?" (explicit city — named place wins over IP)
  - "How is the weather in Bangalore?"
- A place name after `in` / `at` / `for` is extracted and sent to wttr.in;
  trailing filler words like "today", "now" and "please" are ignored.

### 5. **Math**
- Keywords: `calculate`, `compute`, `what is`, `what's`, `how much is`, `solve`
- These are generic phrases, so the intent only fires when the utterance
  actually contains an arithmetic expression.
- Examples:
  - "Calculate 2 + 2" → "The answer is 4."
  - "What is 12 * 7?" → "The answer is 84."
  - "What is 10 divided by 4?" → "The answer is 2.5."
  - "How much is 5 plus 3?"
  - "What's 2 to the power of 3?"
- Words `plus`, `minus`, `times`, `divided by`, `multiplied by`, `over`,
  `to the power of` and `^` are normalised to operators. Brackets, `+ - * / // % **` are supported; the expression is parsed with Python's `ast` whitelist (numbers and operators only — no `eval`, no names, no calls) and exponents above 100 are rejected.
- "What's the weather?" and "What is the time?" are untouched — they still route to weather/time.

### 6. **Reminders**
- Reminders are in memory by default; pass `--storage ~/.jarvis/reminders.json`
  (or `VoiceAgent(storage_path=...)`) to keep them across sessions. Writes are
  atomic and a corrupt file degrades to an empty list instead of crashing.
- Keywords: `remind`, `set reminder`, `set a reminder`, `remember` (set);
  `show reminders`, `show me my reminders` (show); `clear reminders`,
  `clear all reminders` (clear); `delete reminder 2` / `delete the second reminder`
  (delete one by number)
- Examples:
  - "Remind me to buy groceries"
  - "Set a reminder for the meeting"
  - "Show me my reminders"
  - "Clear all reminders"
  - "Delete reminder 2" (removes just reminder #2, by number or ordinal)

### 7. **Open Application**
- Keywords: `open`, `launch`
- Examples:
  - "Open notepad"
  - "Launch Chrome"
  - Supported apps: notepad, calculator, chrome, firefox, vscode, spotify, vlc

### 8. **Web Search**
- Keywords: `search`, `find`, `look up`
- Examples:
  - "Search for Python tutorials"
  - "Find information about machine learning"

### 9. **Goodbye**
- Keywords: `bye`, `goodbye`, `exit`, `quit`
- Examples:
  - "Goodbye"
  - "Exit"

### Special Commands
- `help` or `?` - Show help information
- `reminders` - Show all reminders
- `python agent.py --text-mode --storage ~/.jarvis/reminders.json` - Keep reminders between runs

## Usage Examples

### Example 1: Basic Voice Mode
```python
from agent import VoiceAgent

agent = VoiceAgent(name="JARVIS", use_voice=True)
agent.start()
```

### Example 2: Text Mode
```python
from agent import VoiceAgent

agent = VoiceAgent(name="JARVIS", use_voice=False)
agent.start()
```

### Example 3: Add Custom Commands
```python
from agent import VoiceAgent

agent = VoiceAgent(name="JARVIS", use_voice=False)

# Add custom command
agent.add_custom_command(
    intent_name="joke",
    keywords=["tell joke", "make me laugh"],
    responses=["Why did the chicken cross the road?"],
    action="tell_joke"
)

agent.start()
```

### Example 4: Custom Action Handlers
```python
from agent import VoiceAgent
from action_executor import ActionExecutor

class CustomExecutor(ActionExecutor):
    def execute(self, intent_name, parameters=None):
        if intent_name == "custom_action":
            print("Executing custom action!")
            return True
        return super().execute(intent_name, parameters)

agent = VoiceAgent(name="JARVIS", use_voice=False)
agent.action_executor = CustomExecutor(agent.voice_output)
agent.start()
```

## Configuration

Edit `config.py` to customize:

- **Commands**: Add or modify supported intents
- **Keywords**: Change trigger words
- **Responses**: Customize agent responses
- **Speech Recognition**: Adjust language, timeout, phrase limit
- **Text-to-Speech**: Modify speech rate and volume

Example:
```python
COMMANDS = {
    "greeting": {
        "keywords": ["hello", "hi", "hey"],
        "responses": ["Hello! I'm JARVIS."],
        "action": "respond"
    },
    # Add more commands...
}
```

## API Reference

### VoiceAgent

Main class orchestrating the voice agent.

```python
# Initialize
agent = VoiceAgent(name="JARVIS", use_voice=True)

# Start agent
agent.start()

# Add custom command (per-agent instance; global config is not mutated)
agent.add_custom_command(
    intent_name="name",
    keywords=["keyword1", "keyword2"],
    responses=["Response template"],
    action="action_name"
)

# For actions that are not built in, pass a handler (called as
# handler(intent_config, parameters)); see example3_custom_commands.py.
# Daily progress and upcoming improvements are tracked in DAILY_LOG.md.
```

### IntentRecognizer

Handles NLP and intent recognition.

```python
recognizer = IntentRecognizer()

# Recognize intent
intent_name, confidence, entities = recognizer.recognize_intent("what time is it?")

# Extract parameters
params = recognizer.extract_parameters(user_text, intent_name)
```

### VoiceInput / VoiceOutput

Handle voice I/O operations.

```python
# Voice input
voice_input = VoiceInput()
text = voice_input.listen()
command = voice_input.listen_for_command("Say something:")

# Voice output
voice_output = VoiceOutput()
voice_output.speak("Hello!")
voice_output.set_voice_gender("female")
voice_output.set_speed(150)
```

### ActionExecutor

Executes recognized intents.

```python
executor = ActionExecutor(voice_output)

# Execute action
executor.execute("time")
executor.execute("search", {"query": "Python"})

# Get reminders
reminders = executor.get_reminders()
executor.clear_reminders()
```

## Advanced Features

### Extending with Custom Actions

Create your own action handlers by subclassing `ActionExecutor`:

```python
class MyExecutor(ActionExecutor):
    def execute(self, intent_name, parameters=None):
        if intent_name == "my_custom_action":
            # Your custom logic here
            self.voice_output.speak("Action executed!")
            return True
        return super().execute(intent_name, parameters)
```

### NLP Customization

Modify intent recognition by adjusting `nlp_engine.py`:

```python
# Adjust confidence threshold
CONFIDENCE_THRESHOLD = 0.6

# Add custom entity extraction
def _extract_custom_entities(self, text):
    # Your extraction logic
    pass
```

### Integration with Other Systems

JARVIS can be integrated with:
- Smart home systems (using action handlers)
- Chat applications (text-only mode)
- IoT devices (custom action executors)
- Databases (store reminders, logs)

## Troubleshooting

### "No module named 'speech_recognition'"
- Install dependencies: `pip install -r requirements.txt`
- Make sure you're in the correct virtual environment if using one

### "libespeak.so.1: cannot open shared object file"
- Install espeak library: `sudo apt-get install espeak`
- The agent will run in text-only mode if unavailable
- This is expected in cloud environments without audio support

### "No microphone detected"
- Check if microphone is properly connected
- Test with text mode: `python agent.py --text-mode`
- Verify microphone permissions

### "Speech not recognized"
- Speak clearly and slowly
- Reduce background noise
- Check internet connection (for Google Speech Recognition)
- Increase `phrase_time_limit` in config.py

### "Action not executing"
- Check if application is installed
- Verify correct keywords in config.py
- Run with text-mode to test intent recognition

### "Import errors"
- Ensure all requirements are installed: `pip install -r requirements.txt`
- Use Python 3.9+
- Create virtual environment if needed

## Performance Tips

1. **Reduce latency**: Run in text mode for development
2. **Improve accuracy**: Speak clearly and use standard keywords
3. **Better responses**: Extend command keywords for more variations
4. **Custom intents**: Add domain-specific commands for better accuracy

## Future Enhancements

- 🤖 Machine learning model for improved intent recognition
- 🌍 Multi-language support
- 🔌 Plugin system for third-party integrations
- 📊 Analytics and usage statistics
- 🔐 User authentication
- ☁️ Cloud-based NLP backend
- 🎓 Context-aware conversations
- 📱 Mobile app interface

## Privacy & Data Flow

Know what leaves your machine:

- **Voice mode:** microphone audio is sent to Google's free speech
  recognition API (`recognize_google`) for transcription. There is no
  offline STT option.
- **Weather:** a request to wttr.in. If you name a city, that place name
  is sent in the URL; otherwise the reported location is derived from
  your public IP (which is visible to wttr.in either way).
- **Web search:** your query is opened as a Google search URL in your
  browser.
- **Logging:** recognised speech and user input are written to the log
  at INFO level. Run with `--log-level WARNING` to keep transcripts
  out of logs.
- **Text mode** otherwise runs entirely locally; reminders and
  conversation history are kept in memory only.

## Dependencies

Runtime (see `pyproject.toml` / `requirements.txt`):

- **SpeechRecognition**: Voice input capture
- **pyttsx3**: Text-to-speech (needs espeak/espeak-ng on Linux)
- **requests**: HTTP requests for weather

Optional:

- **PyAudio** (`pip install ".[voice]"`): required for microphone input
  in voice mode; without it the agent falls back to text mode

## Contributing

Feel free to extend JARVIS with:
- New commands and intents
- Better NLP algorithms
- Additional action handlers
- Improved voice quality
- Language support
- Test cases

## License

MIT License - Feel free to use for personal and commercial projects.

## Support

For issues, questions, or suggestions:
1. Check the troubleshooting section
2. Review example files
3. Refer to inline code documentation
4. Create detailed issue reports

---

**Happy coding with JARVIS! 🚀**