# JARVIS Quick Start

## Install

```bash
git clone https://github.com/pranavbhargav/JARVIS.git
cd JARVIS
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install .                   # installs deps + the `jarvis` command
```

Voice mode additionally needs a microphone, PyAudio (with system
PortAudio libraries), and — on Linux — espeak for speech output:

```bash
sudo apt-get install espeak portaudio19-dev   # Debian/Ubuntu
pip install ".[voice]"
```

## Run

```bash
jarvis --text-mode              # console only; no mic/TTS initialised
python agent.py --text-mode     # same, without installing
jarvis                          # voice mode (falls back to text if no mic)
jarvis --text-mode --tts        # text input, spoken replies
jarvis --no-tts                 # voice input, console-only replies
```

## Try these (text mode)

- `hello`
- `what time is it`
- `what's the weather` *(needs internet; location is by public IP)*
- `remind me to buy milk`
- `show me my reminders`
- `clear reminders`
- `open notepad` *(if installed; see `ActionExecutor.APP_COMMANDS`)*
- `search for python tutorials` *(opens your browser)*
- `tell me a joke`
- `help`, `goodbye`

## Examples

| File | Shows |
|------|-------|
| `example1_basic_voice.py` | Voice-mode agent |
| `example2_text_mode.py` | Text-mode agent |
| `example3_custom_commands.py` | `add_custom_command()` with custom handlers |
| `example4_advanced.py` | Subclassing `ActionExecutor` |

## Tests

```bash
python -m unittest test_agent
```

## More

- Full feature/usage docs: [README.md](README.md)
- Extending JARVIS: [DEVELOPER_GUIDE.md](DEVELOPER_GUIDE.md)
- Using JARVIS as a library: [INTEGRATION_GUIDE.md](INTEGRATION_GUIDE.md)
- Daily improvement history: [DAILY_LOG.md](DAILY_LOG.md)
