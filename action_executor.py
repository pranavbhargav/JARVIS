"""
JARVIS Voice Agent - Action Executor
Executes actions based on recognized intents with comprehensive error handling
"""

import ast
import operator
import os
import shlex
import subprocess
import webbrowser
from copy import deepcopy
import random
import re
import logging
from urllib.parse import quote, quote_plus
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Callable, List
from config import COMMANDS
from storage import ReminderStore
from enum import Enum

# Setup logging
logger = logging.getLogger(__name__)


class ActionType(Enum):
    """Enumeration of supported action types"""
    RESPOND = "respond"
    GET_TIME = "get_time"
    GET_DATE = "get_date"
    GET_WEATHER = "get_weather"
    SET_REMINDER = "set_reminder"
    SHOW_REMINDERS = "show_reminders"
    CLEAR_REMINDERS = "clear_reminders"
    DELETE_REMINDER = "delete_reminder"
    OPEN_APPLICATION = "open_application"
    SEARCH_WEB = "search_web"
    CALCULATE = "calculate"
    TELL_JOKE = "tell_joke"
    EXIT = "exit"


class ActionExecutor:
    """Executes actions based on recognized intents with full error handling and logging"""
    
    # Default joke collection
    DEFAULT_JOKES: List[str] = [
        "Why did the programmer quit his job? Because he didn't get arrays!",
        "Why do Java developers wear glasses? Because they don't C#!",
        "How many programmers does it take to change a light bulb? None, that's a hardware problem!",
        "Why was the computer cold? It left its Windows open!",
        "Why do Java developers never get lonely? They're always with their Object-Oriented friends!",
    ]
    
    # Application command mappings per OS
    APP_COMMANDS: Dict[str, Dict[str, str]] = {
        "notepad": {
            "nt": "notepad.exe",
            "default": "gedit"
        },
        "calculator": {
            "nt": "calc.exe",
            "default": "gnome-calculator"
        },
        "chrome": {
            "nt": "chrome.exe",
            "default": "chrome"
        },
        "firefox": {
            "nt": "firefox.exe",
            "default": "firefox"
        },
        "vscode": {
            "nt": "code.exe",
            "default": "code"
        },
        "terminal": {
            "nt": "cmd.exe",
            "default": "gnome-terminal"
        },
        "spotify": {
            "nt": "spotify.exe",
            "default": "spotify"
        },
        "vlc": {
            "nt": "vlc.exe",
            "default": "vlc"
        }
    }
    
    def __init__(
        self,
        voice_output,
        commands: Optional[Dict[str, Any]] = None,
        store: Optional[ReminderStore] = None,
        storage_path: Optional[os.PathLike] = None,
    ):
        """
        Initialize ActionExecutor

        Args:
            voice_output: VoiceOutput instance for speaking responses
            commands: Optional command table. When omitted, a private deep
                copy of ``config.COMMANDS`` is used. When supplied, the
                mapping is used as-is (shared ownership) — ``VoiceAgent``
                passes its own table so custom commands registered on the
                agent are visible here too.
            store: Optional :class:`storage.ReminderStore` used to persist
                reminders across sessions. When omitted (and
                ``storage_path`` is not given) reminders are in-memory
                only, which is the historical behaviour.
            storage_path: Convenience shortcut: build a ``ReminderStore``
                for this path. Pass ``""`` to force a disabled store.
                Ignored when ``store`` is supplied.
        """
        self.voice_output = voice_output
        self.commands = commands if commands is not None else deepcopy(COMMANDS)
        # Per-instance copy of the class template: add_application_command()
        # must not leak registrations into other instances via the class dict.
        self.APP_COMMANDS: Dict[str, Dict[str, str]] = {
            app: dict(cfg) for app, cfg in self.__class__.APP_COMMANDS.items()
        }
        # Handlers for custom intents / custom action names (see
        # register_custom_handler / register_action_handler).
        self.custom_handlers: Dict[str, Callable] = {}
        self.action_handlers_by_name: Dict[str, Callable] = {}
        if store is not None:
            self.store: ReminderStore = store
        elif storage_path is not None:
            self.store = ReminderStore(storage_path) if storage_path != "" else ReminderStore(None)
        else:
            self.store = ReminderStore(None)
        self.reminders: List[Dict[str, Any]] = self._load_reminders()
        # Monotonic; never reused after deletion. Continues past the
        # highest ID restored from disk so a restart cannot hand out an
        # ID that is still in use.
        self._next_reminder_id = (
            max((r["id"] for r in self.reminders if isinstance(r.get("id"), int)), default=0) + 1
        )
        self.jokes: List[str] = self.DEFAULT_JOKES.copy()
        self.action_count = 0  # Track number of actions executed
        
        # Action handler mapping
        self.action_handlers: Dict[ActionType, Callable] = {
            ActionType.RESPOND: self._handle_response,
            ActionType.GET_TIME: self._handle_get_time,
            ActionType.GET_DATE: self._handle_get_date,
            ActionType.GET_WEATHER: self._handle_get_weather,
            ActionType.SET_REMINDER: self._handle_set_reminder,
            ActionType.SHOW_REMINDERS: self._handle_show_reminders,
            ActionType.CLEAR_REMINDERS: self._handle_clear_reminders,
            ActionType.DELETE_REMINDER: self._handle_delete_reminder,
            ActionType.OPEN_APPLICATION: self._handle_open_app,
            ActionType.SEARCH_WEB: self._handle_search_web,
            ActionType.CALCULATE: self._handle_calculate,
            ActionType.TELL_JOKE: self._handle_tell_joke,
            ActionType.EXIT: self._handle_exit,
        }
        
        logger.info("ActionExecutor initialized successfully")

    def _load_reminders(self) -> List[Dict[str, Any]]:
        """Restore persisted reminders, assigning IDs to any that lack one."""
        loaded = self.store.load()
        if not self.store.enabled or not loaded:
            return loaded

        highest = max(
            (r["id"] for r in loaded if isinstance(r.get("id"), int)), default=0
        )
        next_id = highest + 1
        for reminder in loaded:
            if reminder.get("id") is None:
                reminder["id"] = next_id
                next_id += 1
        logger.info(
            f"Restored {len(loaded)} reminder(s) from {self.store.path}"
        )
        return loaded

    def _persist_reminders(self) -> None:
        """Write the current reminder list to the store (no-op if disabled)."""
        if self.store.enabled:
            self.store.save(self.reminders)

    def register_custom_handler(self, intent_name: str, handler: Callable) -> None:
        """Register a handler for one specific (custom) intent name.

        The handler is called as ``handler(intent_config, parameters)`` and
        takes precedence over the built-in action dispatch. Returning
        ``False`` signals failure; any other return value means success.
        """
        if not callable(handler):
            raise ValueError("handler must be callable")
        self.custom_handlers[intent_name] = handler
        logger.info(f"Custom handler registered for intent: {intent_name}")

    def register_action_handler(self, action_name: str, handler: Callable) -> None:
        """Register a handler for a (custom) action string.

        Use this when several intents share a custom ``action`` value that
        is not one of the built-in ``ActionType`` values. Handler signature
        matches :meth:`register_custom_handler`.
        """
        if not callable(handler):
            raise ValueError("handler must be callable")
        self.action_handlers_by_name[action_name] = handler
        logger.info(f"Custom handler registered for action: {action_name}")

    def execute(self, intent_name: str, parameters: Optional[Dict[str, Any]] = None) -> bool:
        """
        Execute action based on intent
        
        Args:
            intent_name: Name of the intent to execute
            parameters: Optional parameters for the intent
            
        Returns:
            True if execution was successful, False otherwise
        """
        try:
            logger.info(f"Executing intent: {intent_name}")

            # Handlers assume a dict (or None); normalize anything else so
            # a bad caller cannot crash a handler with AttributeError.
            if parameters is not None and not isinstance(parameters, dict):
                logger.warning(f"Ignoring non-dict parameters for {intent_name}: {parameters!r}")
                parameters = {}

            # Custom per-intent handlers win over everything else, and may
            # be registered for intents that are not in the command table.
            if intent_name in self.custom_handlers:
                result = self.custom_handlers[intent_name](
                    self.commands.get(intent_name, {}), parameters
                )
                if result is False:
                    return False
                self.action_count += 1
                logger.info(f"Action executed successfully: {intent_name} (Total: {self.action_count})")
                return True

            if intent_name not in self.commands:
                logger.warning(f"Unknown intent: {intent_name}")
                self.voice_output.speak("I'm not sure what you mean.")
                return False

            intent_config = self.commands[intent_name]
            action_type_str = intent_config.get("action")

            # Validate action type (custom named actions are allowed too)
            try:
                action_type = ActionType(action_type_str)
            except ValueError:
                named_handler = self.action_handlers_by_name.get(action_type_str)
                if named_handler is None:
                    logger.error(f"Unknown action type: {action_type_str}")
                    self.voice_output.speak("I can't perform that action yet.")
                    return False
                result = named_handler(intent_config, parameters)
                if result is False:
                    return False
                self.action_count += 1
                logger.info(f"Action executed successfully: {intent_name} (Total: {self.action_count})")
                return True
            
            # Get and execute handler. Built-in handlers return True/False;
            # only successful actions are counted and reported as success
            # (previously every handler "succeeded", even unknown-app and
            # failed-weather paths, which inflated stats and logs).
            handler = self.action_handlers.get(action_type)
            if handler:
                result = handler(intent_config, parameters)
                if result is False:
                    logger.warning(f"Action did not complete: {intent_name}")
                    return False
                self.action_count += 1
                logger.info(f"Action executed successfully: {intent_name} (Total: {self.action_count})")
                return True
            else:
                logger.error(f"No handler for action type: {action_type}")
                self.voice_output.speak("I can't perform that action yet.")
                return False
                
        except Exception as e:
            logger.error(f"Error executing intent '{intent_name}': {e}", exc_info=True)
            self.voice_output.speak("An error occurred while performing that action.")
            return False
    
    def _handle_response(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Handle simple text response"""
        try:
            response = random.choice(intent_config["responses"])
            self.voice_output.speak(response)
            logger.debug(f"Response spoken: {response}")
            return True
        except Exception as e:
            logger.error(f"Error handling response: {e}")
            return False

    def _handle_get_time(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Get and speak current time"""
        try:
            current_time = datetime.now().strftime("%I:%M %p")
            response = random.choice(intent_config["responses"]).format(data=current_time)
            self.voice_output.speak(response)
            logger.info(f"Time provided: {current_time}")
            return True
        except Exception as e:
            logger.error(f"Error getting time: {e}")
            self.voice_output.speak("I couldn't get the current time.")
            return False

    def _handle_get_date(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Get and speak current date"""
        try:
            current_date = datetime.now().strftime("%A, %B %d, %Y")
            response = random.choice(intent_config["responses"]).format(data=current_date)
            self.voice_output.speak(response)
            logger.info(f"Date provided: {current_date}")
            return True
        except Exception as e:
            logger.error(f"Error getting date: {e}")
            self.voice_output.speak("I couldn't get the current date.")
            return False
    
    def _handle_get_weather(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Fetch and speak weather information"""
        # Import guarded separately: previously `import requests` sat in
        # the same try as `except requests.exceptions...`, so a missing
        # requests package raised UnboundLocalError while evaluating the
        # except clause, masking the real ImportError.
        try:
            import requests
        except ImportError as e:
            logger.error(f"requests package not available: {e}")
            self.voice_output.speak("Sorry, I couldn't fetch weather information.")
            return False

        try:
            location = ""
            if parameters:
                raw_location = parameters.get("location")
                if isinstance(raw_location, str):
                    location = raw_location.strip()

            # wttr.in resolves a named place when given one; without a
            # location it falls back to the caller's IP-based location.
            # The place name is a *path* segment, so encode spaces as %20
            # (quote) rather than '+' (quote_plus, meant for query strings).
            url = (
                f"https://wttr.in/{quote(location, safe='')}?format=3"
                if location else "https://wttr.in/?format=3"
            )
            logger.debug(f"Fetching weather data from {url}...")
            response = requests.get(url, timeout=5)
            response.raise_for_status()
            weather_data = response.text.strip()
            if not weather_data:
                logger.error("Weather service returned empty response")
                self.voice_output.speak("Sorry, I couldn't fetch weather information.")
                return False

            response_text = random.choice(intent_config["responses"]).format(data=weather_data)
            self.voice_output.speak(response_text)
            logger.info(f"Weather data retrieved: {weather_data}")
            return True

        except requests.exceptions.RequestException as e:
            logger.error(f"Weather API request error: {e}")
            self.voice_output.speak("Sorry, I couldn't fetch weather information.")
            return False

        except Exception as e:
            logger.error(f"Weather handling error: {e}")
            self.voice_output.speak("Sorry, I couldn't fetch weather information.")
            return False
    
    def _handle_set_reminder(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Set a reminder"""
        try:
            raw_text = parameters.get("reminder_text") if parameters else None
            reminder_text = str(raw_text).strip() if raw_text is not None else ""

            if not reminder_text:
                # Never invent a reminder: a bare "remind me" (or a
                # mis-routed "show me my reminders") used to create a
                # phantom reminder literally reading "Reminder set".
                self.voice_output.speak("What would you like me to remind you about?")
                logger.warning("Reminder requested without text; nothing stored")
                return False

            reminder = {
                "text": reminder_text,
                "created_at": datetime.now(),
                "id": self._next_reminder_id,
            }
            self._next_reminder_id += 1

            self.reminders.append(reminder)
            self._persist_reminders()
            response = random.choice(intent_config["responses"]).format(data=reminder_text)
            self.voice_output.speak(response)
            logger.info(f"Reminder set: {reminder_text} (ID: {reminder['id']})")
            return True

        except Exception as e:
            logger.error(f"Error setting reminder: {e}")
            self.voice_output.speak("I couldn't set the reminder.")
            return False

    def _handle_show_reminders(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Speak the current reminder list"""
        try:
            if not self.reminders:
                self.voice_output.speak("You don't have any reminders set.")
                return True
            listing = "; ".join(
                f"[{reminder['id']}] {reminder['text']}" for reminder in self.reminders
            )
            message = f"You have {len(self.reminders)} reminder(s): {listing}"
            try:
                message = random.choice(intent_config["responses"]).format(data=message)
            except Exception:
                pass  # fall back to the composed message
            self.voice_output.speak(message)
            logger.info(f"Spoke {len(self.reminders)} reminder(s)")
            return True
        except Exception as e:
            logger.error(f"Error showing reminders: {e}")
            self.voice_output.speak("Error retrieving reminders.")
            return False

    def _handle_clear_reminders(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Clear all reminders"""
        try:
            count = len(self.reminders)
            self.reminders.clear()
            self._persist_reminders()
            if count:
                message = f"Cleared {count} reminder(s)."
            else:
                message = "You don't have any reminders set."
            try:
                message = random.choice(intent_config["responses"]).format(data=message)
            except Exception:
                pass  # fall back to the composed message
            self.voice_output.speak(message)
            logger.info(f"Cleared all reminders ({count} total)")
            return True
        except Exception as e:
            logger.error(f"Error clearing reminders: {e}")
            self.voice_output.speak("I couldn't clear the reminders.")
            return False
    
    def _handle_delete_reminder(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Delete one reminder by ID."""
        try:
            raw_id = (parameters or {}).get("reminder_id")
            if raw_id is None:
                self.voice_output.speak("Which reminder number would you like to delete?")
                logger.warning("Targeted reminder deletion requested without an ID")
                return False

            try:
                reminder_id = int(raw_id)
            except (TypeError, ValueError):
                self.voice_output.speak("I couldn't understand that reminder number.")
                return False

            # Snapshot the text before deleting so the confirmation can name it.
            target = next(
                (r for r in self.reminders if r.get("id") == reminder_id), None
            )
            if target is None:
                self.voice_output.speak(f"I couldn't find reminder number {reminder_id}.")
                logger.warning(f"Reminder {reminder_id} not found for deletion")
                return False

            self.clear_reminder_by_id(reminder_id)
            message = f"Deleted reminder {reminder_id}: {target['text']}"
            try:
                message = random.choice(intent_config["responses"]).format(data=message)
            except Exception:
                pass  # fall back to the composed message
            self.voice_output.speak(message)
            logger.info(f"Deleted reminder {reminder_id}: {target['text']}")
            return True

        except Exception as e:
            logger.error(f"Error deleting reminder: {e}")
            self.voice_output.speak("I couldn't delete that reminder.")
            return False

    def _handle_open_app(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Open an application"""
        app = None  # bound before try: except blocks below reference it
        try:
            app = parameters.get("app") if parameters else None

            if not app:
                self.voice_output.speak("Which application would you like me to open?")
                logger.warning("No application specified")
                return False

            app_lower = str(app).lower()

            if app_lower not in self.APP_COMMANDS:
                logger.warning(f"Unknown application: {app}")
                self.voice_output.speak(f"I don't know how to open {app}.")
                return False

            # Get appropriate command for OS
            app_cmd_config = self.APP_COMMANDS[app_lower]
            command = app_cmd_config.get(
                os.name,
                app_cmd_config.get("default", app_lower)
            )

            logger.debug(f"Opening application with command: {command}")
            subprocess.Popen(shlex.split(command) if os.name != "nt" else command)

            response = random.choice(intent_config["responses"]).format(data=app)
            self.voice_output.speak(response)
            logger.info(f"Application opened: {app}")
            return True

        except FileNotFoundError:
            logger.error(f"Application not found: {app}")
            self.voice_output.speak(f"I couldn't find {app} on your system.")
            return False

        except Exception as e:
            logger.error(f"Error opening app '{app}': {e}")
            self.voice_output.speak(f"I couldn't open {app}.")
            return False
    
    # Safe arithmetic: only numeric literals and + - * / // % ** with unary
    # signs are accepted, so no attribute access, calls or names can run.
    _BIN_OPS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }
    _UNARY_OPS = {ast.UAdd: operator.pos, ast.USub: operator.neg}

    def evaluate_expression(self, expression: str) -> Optional[float]:
        """Evaluate an arithmetic expression, or return None if unsafe/invalid."""
        if not isinstance(expression, str) or len(expression) > 120:
            return None
        if not re.fullmatch(r"[0-9+\-*/%(). ]+", expression):
            return None
        try:
            tree = ast.parse(expression, mode="eval")
        except SyntaxError:
            return None

        def _eval(node):
            if isinstance(node, ast.Expression):
                return _eval(node.body)
            if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) \
                    and not isinstance(node.value, bool):
                return node.value
            if isinstance(node, ast.BinOp) and type(node.op) in self._BIN_OPS:
                left, right = _eval(node.left), _eval(node.right)
                if type(node.op) is ast.Pow and abs(right) > 100:
                    raise ValueError("exponent too large")
                return self._BIN_OPS[type(node.op)](left, right)
            if isinstance(node, ast.UnaryOp) and type(node.op) in self._UNARY_OPS:
                return self._UNARY_OPS[type(node.op)](_eval(node.operand))
            raise ValueError(f"unsupported expression element: {type(node).__name__}")

        try:
            return _eval(tree)
        except (ValueError, ZeroDivisionError, OverflowError, TypeError):
            return None

    def _handle_calculate(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Evaluate a simple arithmetic expression and speak the result."""
        expression = (parameters or {}).get("expression")
        if not expression:
            self.voice_output.speak("What would you like me to calculate?")
            logger.warning("Calculation requested without an expression")
            return False

        result = self.evaluate_expression(expression)
        if result is None:
            logger.warning(f"Could not evaluate expression: {expression!r}")
            self.voice_output.speak("Sorry, I couldn't calculate that.")
            return False

        if isinstance(result, float) and result.is_integer():
            result = int(result)
        elif isinstance(result, float):
            result = round(result, 6)

        response = random.choice(intent_config["responses"]).format(data=result)
        self.voice_output.speak(response)
        logger.info(f"Calculated {expression} = {result}")
        return True

    def _handle_search_web(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Search on the web"""
        try:
            query = parameters.get("query") if parameters else None

            if not query:
                self.voice_output.speak("What would you like me to search for?")
                logger.warning("No search query provided")
                return False

            search_url = f"https://www.google.com/search?q={quote_plus(str(query))}"
            logger.debug(f"Opening search URL: {search_url}")

            if not webbrowser.open(search_url):
                logger.error("webbrowser.open() reported failure (no browser available?)")
                self.voice_output.speak("I couldn't open a browser to perform the search.")
                return False

            response = random.choice(intent_config["responses"]).format(data=query)
            self.voice_output.speak(response)
            logger.info(f"Web search performed: {query}")
            return True

        except Exception as e:
            logger.error(f"Search error: {e}")
            self.voice_output.speak("I couldn't perform the search.")
            return False
    
    def _handle_tell_joke(self, intent_config: Dict = None, parameters: Optional[Dict] = None) -> bool:
        """Tell a random joke"""
        try:
            joke = random.choice(self.jokes)
            self.voice_output.speak(joke)
            logger.debug(f"Joke told: {joke[:50]}...")
            return True

        except Exception as e:
            logger.error(f"Error telling joke: {e}")
            self.voice_output.speak("I couldn't tell a joke right now.")
            return False

    def _handle_exit(self, intent_config: Dict, parameters: Optional[Dict] = None) -> bool:
        """Handle exit gracefully"""
        try:
            response = random.choice(intent_config["responses"])
            self.voice_output.speak(response)
            logger.info(f"JARVIS shutting down. Total actions executed: {self.action_count}")
            return True

        except Exception as e:
            logger.error(f"Error during exit: {e}")
            return False
    
    def get_reminders(self) -> List[Dict[str, Any]]:
        """
        Get list of all reminders
        
        Returns:
            List of reminder dictionaries
        """
        logger.debug(f"Retrieved {len(self.reminders)} reminders")
        # Copy (list and dicts) so callers cannot mutate internal state.
        return [dict(reminder) for reminder in self.reminders]
    
    def get_pending_reminders(self) -> List[Dict[str, Any]]:
        """
        Get reminders created in the last hour
        
        Returns:
            List of recent reminder dictionaries
        """
        try:
            one_hour_ago = datetime.now() - timedelta(hours=1)
            pending = [
                reminder for reminder in self.reminders
                if reminder["created_at"] > one_hour_ago
            ]
            logger.debug(f"Found {len(pending)} pending reminders")
            return pending
        
        except Exception as e:
            logger.error(f"Error getting pending reminders: {e}")
            return []
    
    def clear_reminders(self) -> None:
        """Clear all reminders"""
        try:
            count = len(self.reminders)
            self.reminders.clear()
            self._persist_reminders()
            logger.info(f"All reminders cleared ({count} total)")
        
        except Exception as e:
            logger.error(f"Error clearing reminders: {e}")
    
    def clear_reminder_by_id(self, reminder_id: int) -> bool:
        """
        Clear a specific reminder by ID
        
        Args:
            reminder_id: ID of the reminder to clear
            
        Returns:
            True if reminder was found and cleared, False otherwise
        """
        try:
            for i, reminder in enumerate(self.reminders):
                if reminder.get("id") == reminder_id:
                    self.reminders.pop(i)
                    self._persist_reminders()
                    logger.info(f"Reminder {reminder_id} cleared")
                    return True
            
            logger.warning(f"Reminder with ID {reminder_id} not found")
            return False
        
        except Exception as e:
            logger.error(f"Error clearing reminder by ID: {e}")
            return False
    
    def add_custom_joke(self, joke: str) -> None:
        """
        Add a custom joke to the joke collection
        
        Args:
            joke: Joke text to add
        """
        try:
            self.jokes.append(joke)
            logger.info(f"Custom joke added (Total jokes: {len(self.jokes)})")
        
        except Exception as e:
            logger.error(f"Error adding custom joke: {e}")
    
    def add_application_command(self, app_name: str, windows_cmd: str, default_cmd: str) -> None:
        """
        Add a custom application command
        
        Args:
            app_name: Name of the application
            windows_cmd: Command for Windows systems
            default_cmd: Command for other systems
        """
        try:
            self.APP_COMMANDS[app_name.lower()] = {
                "nt": windows_cmd,
                "default": default_cmd
            }
            logger.info(f"Application command added: {app_name}")
        
        except Exception as e:
            logger.error(f"Error adding application command: {e}")
    
    def get_action_statistics(self) -> Dict[str, Any]:
        """
        Get statistics about executed actions
        
        Returns:
            Dictionary with action statistics
        """
        return {
            "total_actions": self.action_count,
            "total_reminders": len(self.reminders),
            "available_jokes": len(self.jokes),
            "available_apps": len(self.APP_COMMANDS)
        }
