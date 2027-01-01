"""
JARVIS Voice Agent - Main Agent
Main class that orchestrates the voice agent functionality
"""

import logging
from copy import deepcopy
from typing import Callable, List, Optional, Dict, Any
from voice_io import VoiceInput, VoiceOutput
from nlp_engine import IntentRecognizer
from action_executor import ActionExecutor
from config import COMMANDS
from storage import ReminderStore, DEFAULT_STORAGE_PATH
from config import __version__ as _CONFIG_VERSION

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def _resolve_version() -> str:
    """Return the installed package version, or the in-tree fallback.

    ``pip install .`` records the version in package metadata; running
    from a checkout has no metadata, so ``config.__version__`` (kept in
    sync with pyproject.toml) is used instead.
    """
    try:
        from importlib.metadata import version as _distribution_version
        return _distribution_version("jarvis-voice-agent")
    except Exception:
        return _CONFIG_VERSION


class VoiceAgent:
    """Main voice agent class that orchestrates all components"""

    def __init__(
        self,
        name: str = "JARVIS",
        use_voice: bool = True,
        enable_tts: Optional[bool] = None,
        storage_path: Optional[Any] = None,
    ):
        """
        Initialize the voice agent

        Args:
            name: Agent name
            use_voice: Whether to use voice I/O (True) or text I/O (False)
            enable_tts: Whether to initialise speech output. Defaults to
                the same value as ``use_voice``: voice mode speaks aloud,
                text mode is console-only and never initialises a TTS
                engine (pass True to hear responses while typing).
            storage_path: Where to persist reminders. ``None`` (default)
                disables persistence (in-memory only, the historical
                behaviour); pass a path (see ``storage.DEFAULT_STORAGE_PATH``)
                to keep reminders across sessions.
        """
        self.name = name
        self.use_voice = use_voice
        self.enable_tts = use_voice if enable_tts is None else enable_tts
        self.running = False
        self.conversation_history: list = []

        logger.info(f"Initializing {name} Voice Agent")

        # Initialize components
        self.voice_output = VoiceOutput(enabled=self.enable_tts, name=name)
        self.voice_input = VoiceInput() if use_voice else None

        # Auto-fallback to text mode if voice not available
        if use_voice and self.voice_input and not self.voice_input.voice_available:
            logger.warning("Voice input not available. Switching to text mode.")
            print("\n⚠️ Voice input not available. Switching to text mode.")
            self.use_voice = False
            self.voice_input = None

        # Per-agent command table: a private deep copy of the global config,
        # shared (by reference) with the recognizer and executor below so
        # add_custom_command() updates all three at once without ever
        # mutating config.COMMANDS or other agent instances.
        self.commands: Dict[str, Any] = deepcopy(COMMANDS)
        self.intent_recognizer = IntentRecognizer(commands=self.commands)
        self.action_executor = ActionExecutor(
            self.voice_output,
            commands=self.commands,
            store=ReminderStore(storage_path),
        )

        logger.info(f"Agent initialized in {'voice' if self.use_voice else 'text'} mode")
        self._print_header()

    def add_custom_command(
        self,
        intent_name: str,
        keywords: List[str],
        responses: List[str],
        action: str,
        handler: Optional[Callable] = None,
    ) -> Dict[str, Any]:
        """Register a custom command (intent) on this agent instance only.

        This is the API documented in README/DEVELOPER_GUIDE and used by
        ``example3_custom_commands.py`` / ``example4_advanced.py``.

        Args:
            intent_name: Name of the intent (new, or an existing one to override).
            keywords: Non-empty list of trigger phrases.
            responses: Non-empty list of response templates. Most built-in
                handlers format them with ``{data}``; plain ``respond``
                actions speak them verbatim.
            action: A built-in ``ActionType`` value (e.g. ``"respond"``,
                ``"tell_joke"``), a custom action name registered via
                ``action_executor.register_action_handler()``, or any string
                when ``handler`` is given.
            handler: Optional callable ``handler(intent_config, parameters)``
                invoked for this intent instead of the built-in dispatch.
                Returning ``False`` signals failure.

        Returns:
            The stored intent configuration (a copy).

        Raises:
            ValueError: If any argument is missing/empty or ``handler``
                is not callable.
        """
        if not isinstance(intent_name, str) or not intent_name.strip():
            raise ValueError("intent_name must be a non-empty string")
        for field_name, value in (("keywords", keywords), ("responses", responses)):
            if (
                not isinstance(value, (list, tuple))
                or not value
                or not all(isinstance(v, str) and v.strip() for v in value)
            ):
                raise ValueError(f"{field_name} must be a non-empty list of strings")
        if not isinstance(action, str) or not action.strip():
            raise ValueError("action must be a non-empty string")
        if handler is not None and not callable(handler):
            raise ValueError("handler must be callable or None")

        intent_config: Dict[str, Any] = {
            "keywords": list(keywords),
            "responses": list(responses),
            "action": action,
        }
        self.commands[intent_name] = intent_config

        # If a component was replaced after construction (e.g.
        # ``agent.action_executor = MyExecutor(...)``) it may hold its own
        # command table — keep it in sync so recognition and execution agree.
        for component in (self.intent_recognizer, self.action_executor):
            component_commands = getattr(component, "commands", None)
            if isinstance(component_commands, dict) and component_commands is not self.commands:
                component_commands[intent_name] = deepcopy(intent_config)

        if handler is not None:
            register = getattr(self.action_executor, "register_custom_handler", None)
            if register is None:
                raise ValueError(
                    "action_executor does not support register_custom_handler(); "
                    "pass handler=None and use a built-in action"
                )
            register(intent_name, handler)

        logger.info(f"Custom command registered: {intent_name} (action={action})")
        return deepcopy(intent_config)

    def _print_header(self) -> None:
        """Print agent header"""
        print("\n" + "="*60)
        print(f"🤖 {self.name} Voice Assistant Started")
        print("="*60)
        print(f"Mode: {'Voice 🎤' if self.use_voice else 'Text 📝'}")
        print(f"Version: {_resolve_version()} | Status: Ready")
        print("Type 'help' for commands or speak naturally")
        print("="*60 + "\n")

    def _show_help(self) -> None:
        """Show voice assistant help information"""
        help_text = (
            "I can help you with voice commands like telling the time, "
            "giving the date, checking the weather, setting reminders, "
            "opening applications, searching the web, or telling jokes. "
            "You can also ask for help, show reminders, or exit."
        )
        print("\n" + "="*60)
        print(f"🤖 {self.name} Voice Assistant - Help")
        print("="*60)
        print("I can help with:")
        print("  ⏰ time and date")
        print("  🌤️  weather updates")
        print("  📋 reminders (set, show, clear)")
        print("  📱 opening applications")
        print("  🔍 web search")
        print("  😂 jokes and fun")
        print("  👋 exit when done")
        print("\nSpecial commands:")
        print("  help or ? - Show this help")
        print("  reminders - Show all reminders")
        print("  bye/goodbye - Exit gracefully")
        print("="*60 + "\n")
        self.voice_output.speak(help_text)
        logger.info("Help information displayed")

    def start(self) -> None:
        """Start the voice agent"""
        logger.info(f"Starting {self.name}")
        self.running = True
        try:
            self.voice_output.speak(f"Hello! I'm {self.name}. How can I help you today?")

            while self.running:
                try:
                    if self.use_voice:
                        user_input = self.voice_input.listen()
                    else:
                        user_input = self._get_text_input()

                    if user_input is None:
                        continue

                    self._process_input(user_input)

                except KeyboardInterrupt:
                    logger.info("Keyboard interrupt received")
                    print("\n\n⏹️  Stopping agent...")
                    self.voice_output.speak("Goodbye! It was nice talking to you.")
                    self.running = False
                except Exception as e:
                    logger.error(f"Unexpected error in main loop: {e}", exc_info=True)
                    print(f"❌ Error: {e}")
                    self.voice_output.speak("An error occurred. Please try again.")
        finally:
            # Release the TTS engine on every exit path (goodbye intent,
            # Ctrl-C, EOF). close() is idempotent and optional-method
            # safe for replaced/mock outputs.
            close = getattr(self.voice_output, "close", None)
            if callable(close):
                try:
                    close()
                except Exception as e:
                    logger.debug(f"Error closing voice output: {e}")

    def _get_text_input(self) -> Optional[str]:
        """Get text input from user (for text mode)"""
        try:
            user_input = input("\n📝 You: ").strip()
            if not user_input:
                return None
            logger.debug(f"User input received ({len(user_input)} characters)")
            return user_input
        except EOFError:
            logger.info("EOF received - returning goodbye")
            return "goodbye"
        except Exception as e:
            logger.error(f"Error getting text input: {e}")
            return None

    def _process_input(self, user_input: str) -> None:
        """Process user input and execute the voice assistant response"""
        result = self.handle_message(user_input)
        # Handle exit
        if result.get("intent") == "goodbye":
            logger.info("Goodbye intent received - shutting down")
            self.running = False

    def handle_message(self, user_input: str) -> Dict[str, Any]:
        """Process a single utterance and return a structured result.

        This is the programmatic entry point behind the interactive loop
        and ``--once``: it recognises the intent, extracts parameters,
        executes the action and speaks/prints the reply, then reports
        what happened.

        Args:
            user_input: The utterance to handle.

        Returns:
            A dict with ``input``, ``intent`` (name, or a pseudo-intent
            such as ``"help"``/``"reminders"``/``"unknown"``),
            ``confidence``, ``parameters`` and ``success``. Never raises:
            errors are logged, reported to the user and returned as
            ``success=False``.
        """
        result: Dict[str, Any] = {
            "input": user_input,
            "intent": None,
            "confidence": 0.0,
            "parameters": {},
            "success": False,
        }
        try:
            normalized = (user_input or "").lower().strip()

            # Store in conversation history
            self.conversation_history.append({
                "type": "user",
                "content": user_input,
                "timestamp": self._get_timestamp()
            })

            # Handle special commands
            if normalized in ["help", "?", "what can you do", "list commands"]:
                self._show_help()
                result["intent"] = "help"
                result["success"] = True
                return result

            if normalized in ["reminders", "show reminders", "list reminders"]:
                self._show_reminders()
                result["intent"] = "reminders"
                result["success"] = True
                return result

            # Recognize intent
            logger.debug(f"Recognizing intent for: {user_input}")
            intent_name, confidence, entities = self.intent_recognizer.recognize_intent(user_input)

            if intent_name is None:
                logger.warning(f"Intent not recognized for: {user_input}")
                print("⚠️  Intent not recognized")
                self.voice_output.speak("Sorry, I didn't understand that. Could you please rephrase?")
                result["intent"] = "unknown"
                return result

            result["intent"] = intent_name
            result["confidence"] = confidence

            logger.info(f"Intent recognized: {intent_name} (confidence: {confidence:.2f})")
            print(f"✅ Intent: {intent_name} (confidence: {confidence:.2f})")

            # Extract parameters
            parameters = self.intent_recognizer.extract_parameters(user_input, intent_name)
            logger.debug(f"Extracted parameters: {parameters}")
            result["parameters"] = parameters

            # Execute action
            success = self.action_executor.execute(intent_name, parameters)
            result["success"] = bool(success)

            if success:
                logger.info(f"Action executed successfully: {intent_name}")

            # Store response in history
            self.conversation_history.append({
                "type": "assistant",
                "intent": intent_name,
                "confidence": confidence,
                "timestamp": self._get_timestamp()
            })

            return result

        except Exception as e:
            logger.error(f"Error processing input: {e}", exc_info=True)
            print(f"❌ Error: {e}")
            self.voice_output.speak("An error occurred while processing your request.")
            return result

    def _show_reminders(self) -> None:
        """Show all reminders"""
        try:
            reminders = self.action_executor.get_reminders()
            if not reminders:
                self.voice_output.speak("You don't have any reminders set.")
                print("\n📋 No reminders set.")
                return

            print("\n" + "="*60)
            print("📋 Your Reminders")
            print("="*60)
            for reminder in reminders:
                print(f"  [{reminder.get('id')}] {reminder.get('text')}")
                print(f"      Created: {reminder.get('created_at')}")
            print("="*60)

            reminder_text = f"You have {len(reminders)} reminder(s) set."
            self.voice_output.speak(reminder_text)
            logger.info(f"Displayed {len(reminders)} reminders")
        except Exception as e:
            logger.error(f"Error showing reminders: {e}")
            self.voice_output.speak("Error retrieving reminders.")

    @staticmethod
    def _get_timestamp() -> str:
        """Get current timestamp"""
        from datetime import datetime
        return datetime.now().isoformat()

    def get_conversation_history(self) -> list:
        """Get conversation history"""
        return self.conversation_history

    def clear_history(self) -> None:
        """Clear conversation history"""
        self.conversation_history.clear()
        logger.info("Conversation history cleared")


def main():
    """Main entry point"""
    import argparse

    parser = argparse.ArgumentParser(
        description="JARVIS Voice Agent - Your intelligent voice assistant",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python agent.py              # Run in voice mode
  python agent.py --text-mode  # Run in text mode
  python agent.py --name STELLA # Custom agent name
        """
    )

    parser.add_argument(
        "--text-mode",
        action="store_true",
        help="Run in text mode instead of voice mode (console-only output "
             "unless --tts is given)"
    )
    parser.add_argument(
        "--tts",
        action="store_true",
        help="Enable speech output in text mode (voice mode enables it by default)"
    )
    parser.add_argument(
        "--no-tts",
        action="store_true",
        help="Disable speech output even in voice mode"
    )
    parser.add_argument(
        "--name",
        default="JARVIS",
        help="Agent name (default: JARVIS)"
    )
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {_resolve_version()}",
        help="Show the agent version and exit"
    )
    parser.add_argument(
        "--once",
        metavar="TEXT",
        default=None,
        help="Handle a single utterance, print the reply and exit "
             "(no REPL; implies text input)"
    )
    parser.add_argument(
        "--storage",
        default=None,
        help="Persist reminders to this JSON file (e.g. "
             f"{DEFAULT_STORAGE_PATH})"
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Set logging level"
    )

    args = parser.parse_args()

    # Set logging level
    logging.getLogger().setLevel(args.log_level)
    logger.info(f"Logging level set to {args.log_level}")

    # Speech output: on in voice mode, off in text mode unless --tts;
    # --no-tts forces it off either way.
    if args.no_tts:
        enable_tts = False
    elif args.text_mode or args.once:
        # --once is console-oriented like text mode: speech only on --tts.
        enable_tts = args.tts
    else:
        enable_tts = True

    # Create and start agent
    logger.info(f"Creating agent: {args.name}")
    agent = VoiceAgent(
        name=args.name,
        use_voice=not (args.text_mode or args.once),
        enable_tts=enable_tts,
        storage_path=args.storage,
    )

    if args.once is not None:
        # One-shot mode: no REPL, exit 0 on success and 1 when the
        # utterance was not understood / the action failed.
        try:
            result = agent.handle_message(args.once)
        finally:
            close = getattr(agent.voice_output, "close", None)
            if callable(close):
                close()
        return 0 if result.get("success") else 1

    agent.start()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
