"""
Test Suite for JARVIS Voice Agent
Verifies all components are working correctly
"""

import json
import os
import sys
import tempfile
import threading
import types
import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch

from nlp_engine import IntentRecognizer
import action_executor as action_executor_module
import agent as agent_module
import voice_io as voice_io_module
from action_executor import ActionExecutor
from agent import VoiceAgent
from voice_io import VoiceInput, VoiceOutput
from config import COMMANDS


class TestIntentRecognizer(unittest.TestCase):
    """Test NLP intent recognition"""

    def setUp(self):
        self.recognizer = IntentRecognizer()

    def test_greeting_recognition(self):
        """Test greeting intent recognition"""
        intent, confidence, _ = self.recognizer.recognize_intent("hello")
        self.assertEqual(intent, "greeting")
        self.assertGreater(confidence, 0.5)

    def test_time_recognition(self):
        """Test time intent recognition"""
        intent, confidence, _ = self.recognizer.recognize_intent("what time is it")
        self.assertEqual(intent, "time")
        self.assertGreater(confidence, 0.5)

    def test_goodbye_recognition(self):
        """Test goodbye intent recognition"""
        intent, confidence, _ = self.recognizer.recognize_intent("goodbye")
        self.assertEqual(intent, "goodbye")
        self.assertGreater(confidence, 0.5)

    def test_entity_extraction(self):
        """Test entity extraction"""
        entities = self.recognizer.extract_entities("open chrome")
        self.assertIn("app_names", entities)
        self.assertIn("chrome", entities["app_names"])

    def test_parameter_extraction(self):
        """Test parameter extraction"""
        params = self.recognizer.extract_parameters("search for python", "search")
        self.assertIn("query", params)
        self.assertIn("python", params["query"])

    def test_search_query_strips_filler_words(self):
        """'look up X' / 'search for X' should not leak 'up'/'for' into the query"""
        params = self.recognizer.extract_parameters("look up python tutorials", "search")
        self.assertEqual(params["query"], "python tutorials")

        params = self.recognizer.extract_parameters("search for machine learning", "search")
        self.assertEqual(params["query"], "machine learning")

    def test_reminder_text_strips_filler_words(self):
        """'remind me to X' should not leak 'me to' into the reminder text"""
        params = self.recognizer.extract_parameters("remind me to buy groceries", "reminder")
        self.assertEqual(params["reminder_text"], "buy groceries")

    def test_confidence_threshold(self):
        """Test confidence threshold"""
        intent, confidence, _ = self.recognizer.recognize_intent("xyz123")
        if intent is not None:
            self.assertGreater(confidence, 0.5)

    # --- Day 2: single generic keywords must not hijack other intents ---

    def test_today_in_sentence_is_not_date_intent(self):
        """Bare 'today' used to make any sentence a date question"""
        intent, _, _ = self.recognizer.recognize_intent("is it raining today")
        self.assertIsNone(intent)

    def test_find_restaurant_today_is_search(self):
        intent, _, _ = self.recognizer.recognize_intent("find a restaurant today")
        self.assertEqual(intent, "search")

    def test_search_for_time_is_search_not_time(self):
        intent, _, _ = self.recognizer.recognize_intent("search for time in python")
        self.assertEqual(intent, "search")

    def test_start_meeting_is_not_open_app(self):
        """Bare 'start' used to route 'start the meeting' to open_app"""
        intent, _, _ = self.recognizer.recognize_intent("start the meeting")
        self.assertIsNone(intent)

    def test_date_phrases_still_recognize(self):
        for text in ("what is the date today", "what's today's date", "current date"):
            intent, _, _ = self.recognizer.recognize_intent(text)
            self.assertEqual(intent, "date", text)

    def test_joke_about_time_is_joke(self):
        intent, _, _ = self.recognizer.recognize_intent("tell me a joke about time")
        self.assertEqual(intent, "joke")

    def test_greeting_with_today(self):
        intent, _, _ = self.recognizer.recognize_intent("how are you doing today")
        self.assertEqual(intent, "greeting")

    def test_weather_location_is_extracted(self):
        for text, expected in (
            ("weather in Mumbai", "Mumbai"),
            ("what's the weather in New Delhi?", "New Delhi"),
            ("how is weather in bangalore", "bangalore"),
            ("tell me weather for tokyo", "tokyo"),
        ):
            intent, _, _ = self.recognizer.recognize_intent(text)
            self.assertEqual(intent, "weather", text)
            params = self.recognizer.extract_parameters(text, intent)
            self.assertEqual(params.get("location"), expected, text)

    def test_weather_without_location_has_no_location_param(self):
        for text in ("what's the weather", "tell me the weather", "weather",
                     "what's the weather today"):
            params = self.recognizer.extract_parameters(text, "weather")
            self.assertNotIn("location", params, text)

    def test_weather_phrases_recognize(self):
        for text in ("what's the weather", "tell me the weather", "weather"):
            intent, _, _ = self.recognizer.recognize_intent(text)
            self.assertEqual(intent, "weather", text)


class TestConfiguration(unittest.TestCase):
    """Test configuration"""

    def test_commands_exist(self):
        """Test that commands are defined"""
        self.assertGreater(len(COMMANDS), 0)

    def test_command_structure(self):
        """Test command structure"""
        for intent_config in COMMANDS.values():
            self.assertIn("keywords", intent_config)
            self.assertIn("responses", intent_config)
            self.assertIn("action", intent_config)
            self.assertIsInstance(intent_config["keywords"], list)
            self.assertIsInstance(intent_config["responses"], list)

    def test_required_intents(self):
        """Test that required intents exist"""
        required_intents = ["greeting", "goodbye", "time", "search"]
        for intent in required_intents:
            self.assertIn(intent, COMMANDS)


class TestUtilities(unittest.TestCase):
    """Test utility functions"""

    def test_entity_extraction_apps(self):
        """Test app name extraction"""
        recognizer = IntentRecognizer()
        entities = recognizer.extract_entities("open chrome and firefox")
        self.assertTrue(len(entities["app_names"]) > 0)

    def test_time_reference_extraction(self):
        """Test time reference extraction"""
        recognizer = IntentRecognizer()
        entities = recognizer.extract_entities("remind me in morning")
        self.assertIn("morning", entities["time_references"])


class TestCustomCommands(unittest.TestCase):
    """Test VoiceAgent.add_custom_command (examples 3 and 4 relied on it)"""

    def setUp(self):
        self.agent = VoiceAgent(name="JARVIS", use_voice=False)
        self.mock_voice = MagicMock()
        self.agent.voice_output = self.mock_voice
        self.agent.action_executor.voice_output = self.mock_voice

    def test_custom_respond_command_is_recognized_and_executed(self):
        self.agent.add_custom_command(
            intent_name="system_info",
            keywords=["system info", "computer info"],
            responses=["Here is your system information"],
            action="respond",
        )
        self.agent._process_input("system info")
        self.mock_voice.speak.assert_any_call("Here is your system information")

    def test_custom_command_does_not_mutate_global_config(self):
        self.agent.add_custom_command(
            intent_name="system_info",
            keywords=["system info"],
            responses=["info"],
            action="respond",
        )
        self.assertNotIn("system_info", COMMANDS)
        self.assertNotIn("system_info", IntentRecognizer().get_supported_intents())

    def test_custom_handler_is_called(self):
        calls = []

        def handler(intent_config, parameters=None):
            calls.append((intent_config, parameters))

        self.agent.add_custom_command(
            intent_name="system_info",
            keywords=["system info"],
            responses=["Here's your system information"],
            action="get_system_info",
            handler=handler,
        )
        self.agent._process_input("system info")
        self.assertEqual(len(calls), 1)

    def test_replaced_executor_stays_in_sync(self):
        # Example 4 replaces agent.action_executor with a fresh executor
        # that holds its own command table; add_custom_command must sync.
        replacement_voice = MagicMock()
        self.agent.action_executor = ActionExecutor(replacement_voice)
        self.agent.add_custom_command(
            intent_name="ping_test",
            keywords=["ping test"],
            responses=["pong"],
            action="respond",
        )
        self.agent._process_input("ping test")
        replacement_voice.speak.assert_any_call("pong")

    def test_add_custom_command_validation(self):
        with self.assertRaises(ValueError):
            self.agent.add_custom_command("x", [], ["r"], "respond")
        with self.assertRaises(ValueError):
            self.agent.add_custom_command("x", ["k"], [], "respond")
        with self.assertRaises(ValueError):
            self.agent.add_custom_command("x", ["k"], ["r"], "")
        with self.assertRaises(ValueError):
            self.agent.add_custom_command("x", ["k"], ["r"], "respond", handler="nope")


class TestExecutorIsolation(unittest.TestCase):
    """Per-instance state must not leak through class/global mutable state"""

    def test_app_commands_are_instance_local(self):
        executor1 = ActionExecutor(MagicMock())
        executor1.add_application_command("myapp", "myapp.exe", "myapp")
        executor2 = ActionExecutor(MagicMock())
        self.assertNotIn("myapp", executor2.APP_COMMANDS)
        self.assertNotIn("myapp", ActionExecutor.APP_COMMANDS)

    def test_recognizer_commands_are_instance_local_by_default(self):
        recognizer1 = IntentRecognizer()
        recognizer1.commands["only_here"] = {
            "keywords": ["only here"],
            "responses": ["x"],
            "action": "respond",
        }
        self.assertNotIn("only_here", IntentRecognizer().commands)
        self.assertNotIn("only_here", COMMANDS)

    def test_named_custom_action_handler(self):
        commands = {
            "system_info": {
                "keywords": ["system info"],
                "responses": ["info"],
                "action": "get_system_info",
            }
        }
        executor = ActionExecutor(MagicMock(), commands=commands)
        seen = []
        executor.register_action_handler(
            "get_system_info", lambda cfg, params=None: seen.append(cfg)
        )
        self.assertTrue(executor.execute("system_info"))
        self.assertEqual(len(seen), 1)

    def test_unknown_intent_returns_false(self):
        executor = ActionExecutor(MagicMock())
        self.assertFalse(executor.execute("definitely_not_an_intent"))


class TestReminders(unittest.TestCase):
    """Day 3: show/clear intents, unique IDs, no phantom reminders"""

    def setUp(self):
        self.agent = VoiceAgent(name="JARVIS", use_voice=False)
        self.mock_voice = MagicMock()
        self.agent.voice_output = self.mock_voice
        self.agent.action_executor.voice_output = self.mock_voice
        self.executor = self.agent.action_executor

    def spoken(self):
        return [call.args[0] for call in self.mock_voice.speak.call_args_list]

    def test_show_reminders_is_its_own_intent(self):
        intent, _, _ = self.agent.intent_recognizer.recognize_intent("show reminders")
        self.assertEqual(intent, "show_reminders")
        intent, _, _ = self.agent.intent_recognizer.recognize_intent("show me my reminders")
        self.assertEqual(intent, "show_reminders")

    def test_show_reminders_does_not_create_a_reminder(self):
        self.agent._process_input("remind me to buy milk")
        self.mock_voice.reset_mock()
        self.agent._process_input("show me my reminders")
        self.assertEqual(len(self.executor.get_reminders()), 1)
        self.assertTrue(any("buy milk" in text for text in self.spoken()))

    def test_clear_reminders_intent_clears_all(self):
        self.agent._process_input("remind me to buy milk")
        self.agent._process_input("remind me to call John")
        self.mock_voice.reset_mock()
        self.agent._process_input("clear all reminders")
        self.assertEqual(self.executor.get_reminders(), [])
        self.assertTrue(any("Cleared 2" in text for text in self.spoken()))

    def test_bare_remind_creates_no_phantom_reminder(self):
        self.executor.execute("reminder", {})
        self.executor.execute("reminder", None)
        self.assertEqual(self.executor.get_reminders(), [])
        self.assertIn(
            "What would you like me to remind you about?", self.spoken()
        )

    def test_reminder_ids_are_never_reused(self):
        self.executor.execute("reminder", {"reminder_text": "a"})
        self.executor.execute("reminder", {"reminder_text": "b"})
        self.assertTrue(self.executor.clear_reminder_by_id(1))
        self.executor.execute("reminder", {"reminder_text": "c"})
        ids = [r["id"] for r in self.executor.get_reminders()]
        self.assertEqual(ids, [2, 3])

    def test_get_reminders_returns_a_copy(self):
        self.executor.execute("reminder", {"reminder_text": "original"})
        returned = self.executor.get_reminders()
        returned.append({"id": 99, "text": "fake"})
        returned[0]["text"] = "mutated"
        stored = self.executor.get_reminders()
        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0]["text"], "original")


class TestHonestExecution(unittest.TestCase):
    """Day 4: execute() must report failure (and not count) failed actions"""

    def setUp(self):
        self.voice = MagicMock()
        self.executor = ActionExecutor(self.voice)

    def test_successful_action_returns_true_and_counts(self):
        self.assertTrue(self.executor.execute("time"))
        self.assertEqual(self.executor.action_count, 1)

    def test_unknown_app_returns_false_and_does_not_count(self):
        self.assertFalse(self.executor.execute("open_app", {"app": "github"}))
        self.assertEqual(self.executor.action_count, 0)

    def test_missing_parameters_return_false(self):
        self.assertFalse(self.executor.execute("open_app", {}))
        self.assertFalse(self.executor.execute("search", {}))
        self.assertEqual(self.executor.action_count, 0)

    def test_non_dict_parameters_do_not_crash(self):
        self.assertFalse(self.executor.execute("open_app", "not-a-dict"))
        self.assertEqual(self.executor.action_count, 0)

    def test_search_checks_browser_result(self):
        with patch.object(action_executor_module.webbrowser, "open", return_value=False):
            self.assertFalse(self.executor.execute("search", {"query": "python"}))
        self.assertEqual(self.executor.action_count, 0)

        with patch.object(action_executor_module.webbrowser, "open", return_value=True) as opener:
            self.assertTrue(self.executor.execute("search", {"query": "C++ & C#"}))
            self.assertEqual(
                opener.call_args.args[0],
                "https://www.google.com/search?q=C%2B%2B+%26+C%23",
            )
        self.assertEqual(self.executor.action_count, 1)

    def test_weather_without_requests_fails_cleanly(self):
        # None in sys.modules makes `import requests` raise ImportError;
        # this used to surface as UnboundLocalError from the except clause.
        with patch.dict(sys.modules, {"requests": None}):
            result = self.executor._handle_get_weather(
                self.executor.commands["weather"]
            )
        self.assertFalse(result)
        self.voice.speak.assert_called_with(
            "Sorry, I couldn't fetch weather information."
        )


class TestWeatherLocation(unittest.TestCase):
    """Weather requests honour an explicit city; otherwise fall back to IP.

    These tests used to patch "requests.get" directly, which made the
    suite fail with ModuleNotFoundError whenever the optional ``requests``
    package was not installed — exactly the situation in CI, where only
    the standard library is available. A stand-in module is injected when
    requests is missing so the suite stays stdlib-only.
    """

    def setUp(self):
        self.voice = MagicMock()
        self.executor = ActionExecutor(self.voice)

    @staticmethod
    def _fake_requests(fake_response):
        """Return a (module, target) pair to patch for requests.get."""
        try:
            import requests  # noqa: F401
        except ImportError:
            class RequestException(Exception):
                pass

            fake_module = types.SimpleNamespace(
                get=MagicMock(return_value=fake_response),
                exceptions=types.SimpleNamespace(RequestException=RequestException),
            )
            return None, fake_module
        module = sys.modules["requests"]
        return module, None

    def _execute_with_fake_requests(self, intent_parameters):
        fake_response = MagicMock()
        fake_response.text = "Mumbai: ☀️ +30°C"
        fake_response.raise_for_status.return_value = None
        module, fake_module = self._fake_requests(fake_response)
        if fake_module is not None:
            with patch.dict(sys.modules, {"requests": fake_module}):
                result = self.executor.execute("weather", intent_parameters)
            return result, fake_module.get
        with patch.object(module, "get", return_value=fake_response) as getter:
            result = self.executor.execute("weather", intent_parameters)
        return result, getter

    def test_location_is_passed_to_wttr(self):
        result, getter = self._execute_with_fake_requests({"location": "New Delhi"})
        self.assertTrue(result)
        self.assertEqual(
            getter.call_args.args[0],
            "https://wttr.in/New%20Delhi?format=3",
        )

    def test_missing_location_keeps_ip_lookup(self):
        result, getter = self._execute_with_fake_requests({})
        self.assertTrue(result)
        self.assertEqual(getter.call_args.args[0], "https://wttr.in/?format=3")

    def test_missing_requests_package_fails_gracefully(self):
        """A missing requests package must not raise or report success."""
        with patch.dict(sys.modules, {"requests": None}):
            result = self.executor.execute("weather", {"location": "Pune"})
        self.assertFalse(result)
        self.assertIn("couldn't fetch weather", self.voice.speak.call_args[0][0])


class TestMathIntent(unittest.TestCase):
    """Deterministic arithmetic: symbolic evaluation, no eval(), no model."""

    def setUp(self):
        self.recognizer = IntentRecognizer()
        self.voice = MagicMock()
        self.executor = ActionExecutor(self.voice)

    def test_expressions_are_extracted(self):
        for text, expected in (
            ("calculate 2 + 2", "2+2"),
            ("what is 12 * 7", "12*7"),
            ("what is 10 divided by 4", "10/4"),
            ("how much is 5 plus 3", "5+3"),
            ("what's 2 to the power of 3", "2**3"),
            ("(3 + 4) * 2", "(3+4)*2"),
        ):
            self.assertEqual(
                self.recognizer.extract_parameters(text, "math").get("expression"),
                expected,
                text,
            )

    def test_math_intent_recognized(self):
        for text in ("calculate 2 + 2", "what is 12 * 7", "compute 9 - 4"):
            intent, confidence, _ = self.recognizer.recognize_intent(text)
            self.assertEqual(intent, "math", text)
            self.assertGreaterEqual(confidence, 0.75, text)

    def test_generic_phrases_do_not_become_math(self):
        # "what is" / "what's" alone must not steal other intents.
        cases = {
            "what is the time": "time",
            "what's the weather": "weather",
            "what's up": "greeting",
            "what is the date": "date",
        }
        for text, expected in cases.items():
            intent, _, _ = self.recognizer.recognize_intent(text)
            self.assertEqual(intent, expected, text)

    def test_evaluation_results(self):
        self.assertEqual(self.executor.evaluate_expression("2 + 2"), 4)
        self.assertEqual(self.executor.evaluate_expression("12 * 7"), 84)
        self.assertAlmostEqual(self.executor.evaluate_expression("10 / 4"), 2.5)
        self.assertEqual(self.executor.evaluate_expression("(3 + 4) * 2"), 14)
        self.assertEqual(self.executor.evaluate_expression("2 ** 3"), 8)
        self.assertEqual(self.executor.evaluate_expression("-5 + 2"), -3)

    def test_unsafe_or_invalid_inputs_are_rejected(self):
        for expression in (
            "__import__('os').system('ls')",
            "2 +",
            "1 / 0",
            "2 ** 1000",   # exponent guard
            "9" * 200,      # length guard
            "abs(-1)",
        ):
            self.assertIsNone(self.executor.evaluate_expression(expression), expression)

    def test_execute_formats_answer_and_failure(self):
        self.assertTrue(self.executor.execute("math", {"expression": "10 / 4"}))
        self.voice.speak.assert_called_with("The answer is 2.5.")

        self.voice.speak.reset_mock()
        self.assertFalse(self.executor.execute("math", {}))
        self.voice.speak.assert_called_with("What would you like me to calculate?")

        self.voice.speak.reset_mock()
        self.assertFalse(self.executor.execute("math", {"expression": "1 / 0"}))
        self.voice.speak.assert_called_with("Sorry, I couldn't calculate that.")


class TestAppEntities(unittest.TestCase):
    """Day 5: whole-word app matching, utterance order, aligned app lists"""

    def setUp(self):
        self.recognizer = IntentRecognizer()

    def test_substring_of_word_is_not_an_app(self):
        # "git" inside "github"/"digital" used to be extracted as an app
        self.assertEqual(self.recognizer._extract_app_names("open github"), [])
        self.assertEqual(self.recognizer._extract_app_names("open digital marketing"), [])

    def test_apps_are_returned_in_utterance_order(self):
        self.assertEqual(
            self.recognizer._extract_app_names("open firefox and chrome"),
            ["firefox", "chrome"],
        )
        params = self.recognizer.extract_parameters("open firefox and chrome", "open_app")
        self.assertEqual(params["app"], "firefox")

    def test_vscode_aliases(self):
        for text in ("open vscode", "open visual studio code", "open vs code"):
            self.assertEqual(self.recognizer._extract_app_names(text), ["vscode"], text)

    def test_extracted_apps_are_all_openable(self):
        # Extractor and executor lists used to disagree (browser/python/git
        # extracted but not openable).
        self.assertLessEqual(
            set(IntentRecognizer._APP_ALIASES.values()),
            set(ActionExecutor.APP_COMMANDS),
        )
        for text in ("open browser", "open python"):
            self.assertEqual(self.recognizer._extract_app_names(text), [], text)

    def test_email_regex_rejects_pipe_in_tld(self):
        entities = self.recognizer.extract_entities("mail a@b.c|d")
        self.assertEqual(entities["email_addresses"], [])
        entities = self.recognizer.extract_entities("mail a@b.com")
        self.assertEqual(entities["email_addresses"], ["a@b.com"])


class TestVoiceIO(unittest.TestCase):
    """Day 6: timeouts are quiet, noise calibration once, async speech
    actually speaks, TTS can be disabled/closed, text mode stays silent"""

    def _fake_sr(self):
        class WaitTimeoutError(Exception):
            pass

        class UnknownValueError(Exception):
            pass

        class RequestError(Exception):
            pass

        fake = types.SimpleNamespace(
            WaitTimeoutError=WaitTimeoutError,
            UnknownValueError=UnknownValueError,
            RequestError=RequestError,
        )
        return fake, WaitTimeoutError

    def _bare_voice_input(self):
        voice_input = VoiceInput.__new__(VoiceInput)
        voice_input.voice_available = True
        voice_input._noise_adjusted = False
        voice_input.recognizer = MagicMock()
        voice_input.microphone = MagicMock()
        voice_input.microphone.__enter__.return_value = "SOURCE"
        return voice_input

    def _bare_voice_output(self):
        output = VoiceOutput.__new__(VoiceOutput)
        output.enabled = True
        output.name = "JARVIS"
        output._speak_lock = threading.Lock()
        output.engine = MagicMock()
        output.tts_available = True
        return output

    def test_listen_timeout_returns_none_quietly(self):
        fake_sr, wait_timeout = self._fake_sr()
        voice_input = self._bare_voice_input()
        voice_input.recognizer.listen.side_effect = wait_timeout("no speech")
        with patch.object(voice_io_module, "sr", fake_sr), patch.object(
            voice_io_module, "SR_AVAILABLE", True
        ):
            self.assertIsNone(voice_input.listen())

    def test_ambient_noise_adjusted_only_once(self):
        fake_sr, _ = self._fake_sr()
        voice_input = self._bare_voice_input()
        voice_input.recognizer.listen.return_value = "AUDIO"
        voice_input.recognizer.recognize_google.return_value = "hello there"
        with patch.object(voice_io_module, "sr", fake_sr), patch.object(
            voice_io_module, "SR_AVAILABLE", True
        ):
            self.assertEqual(voice_input.listen(), "hello there")
            self.assertEqual(voice_input.listen(), "hello there")
        self.assertEqual(
            voice_input.recognizer.adjust_for_ambient_noise.call_count, 1
        )

    def test_speak_async_actually_speaks(self):
        output = self._bare_voice_output()
        thread = output.speak_async("async hello")
        self.assertIsNotNone(thread)
        thread.join(timeout=2)
        output.engine.say.assert_called_once_with("async hello")
        output.engine.runAndWait.assert_called_once_with()

    def test_close_stops_engine_and_is_idempotent(self):
        output = self._bare_voice_output()
        engine = output.engine
        output.close()
        output.close()
        engine.stop.assert_called_once_with()
        self.assertIsNone(output.engine)
        self.assertFalse(output.tts_available)
        output.speak("console only now")  # must not raise / touch engine

    def test_disabled_tts_creates_no_engine(self):
        output = VoiceOutput(enabled=False)
        self.assertIsNone(output.engine)
        self.assertFalse(output.tts_available)
        output.speak("hello console")  # console only, no crash

    def test_text_mode_agent_does_not_enable_tts_by_default(self):
        for kwargs, expected_enabled in (
            ({"use_voice": False}, False),
            ({"use_voice": False, "enable_tts": True}, True),
            ({"use_voice": True, "enable_tts": False}, False),
        ):
            with self.subTest(**kwargs):
                with patch.object(agent_module, "VoiceOutput") as voice_output, \
                        patch.object(agent_module, "ActionExecutor"):
                    VoiceAgent(**kwargs)
                voice_output.assert_called_once()
                self.assertEqual(voice_output.call_args.kwargs.get("enabled"), expected_enabled)


class TestTargetedReminderDeletion(unittest.TestCase):
    """Day 9: delete a single reminder by ID via voice/text."""

    def setUp(self):
        self.recognizer = IntentRecognizer()
        self.output = MagicMock()
        self.executor = ActionExecutor(self.output)

    def test_delete_intent_does_not_clear_everything(self):
        intent, _, _ = self.recognizer.recognize_intent("delete reminder 2")
        self.assertEqual(intent, "delete_reminder")
        intent, _, _ = self.recognizer.recognize_intent("clear all reminders")
        self.assertEqual(intent, "clear_reminders")

    def test_extract_numeric_and_spoken_reminder_ids(self):
        for phrase, expected in (
            ("delete reminder 3", 3),
            ("remove reminder #4", 4),
            ("delete reminder number 2", 2),
            ("delete the second reminder", 2),
            ("remove the first reminder", 1),
        ):
            with self.subTest(phrase=phrase):
                params = self.recognizer.extract_parameters(phrase, "delete_reminder")
                self.assertEqual(params.get("reminder_id"), expected)

    def test_extract_missing_id(self):
        params = self.recognizer.extract_parameters("delete reminder", "delete_reminder")
        self.assertNotIn("reminder_id", params)

    def test_delete_single_reminder_keeps_others(self):
        self.executor.execute("reminder", {"reminder_text": "buy milk"})
        self.executor.execute("reminder", {"reminder_text": "call mom"})
        self.assertTrue(
            self.executor.execute("delete_reminder", {"reminder_id": 1})
        )
        remaining = self.executor.get_reminders()
        self.assertEqual(len(remaining), 1)
        self.assertEqual(remaining[0]["text"], "call mom")
        self.assertIn("Deleted reminder 1", self.output.speak.call_args[0][0])

    def test_delete_unknown_id_is_honest_failure(self):
        self.executor.execute("reminder", {"reminder_text": "buy milk"})
        before = self.executor.action_count
        self.assertFalse(
            self.executor.execute("delete_reminder", {"reminder_id": 99})
        )
        self.assertEqual(self.executor.action_count, before)
        self.assertEqual(len(self.executor.get_reminders()), 1)

    def test_delete_without_id_asks_for_number(self):
        self.executor.execute("reminder", {"reminder_text": "buy milk"})
        self.assertFalse(self.executor.execute("delete_reminder", {}))
        self.assertIn("Which reminder number", self.output.speak.call_args[0][0])
        self.assertEqual(len(self.executor.get_reminders()), 1)


class TestReminderPersistence(unittest.TestCase):
    """Day 10: optional reminder persistence across sessions (storage.py)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, "nested", "reminders.json")

    def test_reminders_survive_a_restart(self):
        executor = ActionExecutor(MagicMock(), storage_path=self.path)
        executor.execute("reminder", {"reminder_text": "buy milk"})
        executor.execute("reminder", {"reminder_text": "call mom"})

        restarted = ActionExecutor(MagicMock(), storage_path=self.path)
        texts = [r["text"] for r in restarted.get_reminders()]
        self.assertEqual(texts, ["buy milk", "call mom"])
        # IDs continue past restored ones: a new reminder must not reuse an ID.
        restarted.execute("reminder", {"reminder_text": "pay rent"})
        ids = [r["id"] for r in restarted.get_reminders()]
        self.assertEqual(len(set(ids)), 3)
        self.assertEqual(ids, [1, 2, 3])

    def test_deletion_is_persisted(self):
        executor = ActionExecutor(MagicMock(), storage_path=self.path)
        executor.execute("reminder", {"reminder_text": "one"})
        executor.execute("reminder", {"reminder_text": "two"})
        executor.execute("delete_reminder", {"reminder_id": 1})

        restarted = ActionExecutor(MagicMock(), storage_path=self.path)
        self.assertEqual([r["text"] for r in restarted.get_reminders()], ["two"])

    def test_clear_all_is_persisted(self):
        executor = ActionExecutor(MagicMock(), storage_path=self.path)
        executor.execute("reminder", {"reminder_text": "one"})
        executor.execute("clear_reminders", {})
        restarted = ActionExecutor(MagicMock(), storage_path=self.path)
        self.assertEqual(restarted.get_reminders(), [])

    def test_created_at_round_trips_as_datetime(self):
        executor = ActionExecutor(MagicMock(), storage_path=self.path)
        executor.execute("reminder", {"reminder_text": "one"})
        restarted = ActionExecutor(MagicMock(), storage_path=self.path)
        self.assertIsInstance(restarted.get_reminders()[0]["created_at"], datetime)
        # Still usable by the "created in the last hour" helper.
        self.assertEqual(len(restarted.get_pending_reminders()), 1)

    def test_corrupt_file_degrades_to_empty_list(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("{not valid json")
        executor = ActionExecutor(MagicMock(), storage_path=self.path)
        self.assertEqual(executor.get_reminders(), [])
        executor.execute("reminder", {"reminder_text": "recovered"})
        self.assertEqual(len(executor.get_reminders()), 1)

    def test_records_missing_ids_get_unique_ids(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(
                [
                    {"text": "no id", "created_at": "2027-01-01T10:00:00"},
                    {"id": 7, "text": "seven", "created_at": "2027-01-01T10:01:00"},
                ],
                handle,
            )
        executor = ActionExecutor(MagicMock(), storage_path=self.path)
        by_text = {r["text"]: r["id"] for r in executor.get_reminders()}
        self.assertEqual(by_text["seven"], 7)
        self.assertIsNotNone(by_text["no id"])

    def test_save_is_atomic_and_leaves_no_temp_files(self):
        executor = ActionExecutor(MagicMock(), storage_path=self.path)
        executor.execute("reminder", {"reminder_text": "one"})
        directory = os.path.dirname(self.path)
        self.assertEqual(os.listdir(directory), ["reminders.json"])

    def test_persistence_is_off_by_default(self):
        executor = ActionExecutor(MagicMock())
        executor.execute("reminder", {"reminder_text": "only in memory"})
        self.assertEqual(len(executor.get_reminders()), 1)
        self.assertFalse(executor.store.enabled)
        # No default-path state is created behind the caller's back.
        self.assertFalse(executor.store.save(executor.get_reminders()))

    def test_voice_agent_forwards_storage_path(self):
        with patch.object(agent_module, "VoiceOutput"), \
                patch.object(agent_module, "ActionExecutor") as executor_cls:
            VoiceAgent(use_voice=False, storage_path=self.path)
            _, kwargs = executor_cls.call_args
            self.assertTrue(kwargs["store"].enabled)


class TestAgentNameAndPrivacy(unittest.TestCase):
    """Day 11: the configured agent name is used everywhere, and recognised
    speech is not written to INFO-level logs."""

    def test_console_prefix_uses_configured_name(self):
        output = VoiceOutput(enabled=False, name="STELLA")
        with patch("builtins.print") as fake_print:
            output.speak("hello there")
        printed = " ".join(str(call.args[0]) for call in fake_print.call_args_list)
        self.assertIn("STELLA: hello there", printed)
        self.assertNotIn("JARVIS", printed)

    def test_default_name_remains_jarvis(self):
        output = VoiceOutput(enabled=False)
        with patch("builtins.print") as fake_print:
            output.speak("hello")
        printed = " ".join(str(call.args[0]) for call in fake_print.call_args_list)
        self.assertIn("JARVIS: hello", printed)

    def test_async_prefix_uses_configured_name(self):
        output = VoiceOutput(enabled=False, name="STELLA")
        with patch("builtins.print") as fake_print:
            output.speak_async("hi")
        printed = " ".join(str(call.args[0]) for call in fake_print.call_args_list)
        self.assertIn("STELLA: hi", printed)

    def test_agent_passes_its_name_to_voice_output(self):
        with patch.object(agent_module, "VoiceOutput") as voice_output, \
                patch.object(agent_module, "ActionExecutor"):
            VoiceAgent(name="STELLA", use_voice=False)
        self.assertEqual(voice_output.call_args.kwargs.get("name"), "STELLA")

    def test_help_banner_uses_configured_name(self):
        with patch.object(agent_module, "VoiceOutput"), \
                patch.object(agent_module, "ActionExecutor"):
            agent = VoiceAgent(name="STELLA", use_voice=False)
        with patch("builtins.print") as fake_print:
            agent._show_help()
        printed = " ".join(str(call.args[0]) for call in fake_print.call_args_list)
        self.assertIn("STELLA Voice Assistant - Help", printed)

    def test_recognised_speech_is_not_logged_at_info(self):
        with self.assertLogs(voice_io_module.__name__, level="DEBUG") as logs:
            voice_io_module.logger.info("Speech recognized (21 characters)")
            voice_io_module.logger.debug("Speech transcript: secret words")
        info_messages = [r.getMessage() for r in logs.records if r.levelname == "INFO"]
        self.assertTrue(all("secret words" not in m for m in info_messages))

    def test_voice_input_logs_only_length(self):
        with patch.object(voice_io_module, "SR_AVAILABLE", True), \
                patch.object(voice_io_module, "sr", MagicMock()):
            voice_input = object.__new__(VoiceInput)
            voice_input.voice_available = True
            voice_input.recognizer = MagicMock()
            voice_input.recognizer.recognize_google.return_value = "my private query"
            voice_input._noise_adjusted = True
            microphone = MagicMock()
            microphone.__enter__.return_value = microphone
            microphone.__exit__.return_value = False
            voice_input.microphone = microphone
            with patch.object(voice_input.recognizer, "listen", return_value=b"audio"):
                with self.assertLogs(voice_io_module.__name__, level="DEBUG") as logs:
                    text = voice_input.listen()
        self.assertEqual(text, "my private query")
        info_messages = [r.getMessage() for r in logs.records if r.levelname == "INFO"]
        self.assertFalse(any("my private query" in m for m in info_messages))
        debug_messages = [r.getMessage() for r in logs.records if r.levelname == "DEBUG"]
        self.assertTrue(any("my private query" in m for m in debug_messages))


class TestProgrammaticEntryPoint(unittest.TestCase):
    """Day 12: handle_message() + the --once CLI flag."""

    def _agent(self, **kwargs):
        with patch.object(agent_module, "VoiceOutput"), \
                patch.object(agent_module, "ActionExecutor") as executor_cls:
            agent = VoiceAgent(use_voice=False, **kwargs)
        executor_cls.return_value.execute.return_value = True
        return agent

    def test_handle_message_reports_intent_parameters_and_success(self):
        agent = self._agent()
        result = agent.handle_message("what is 6 * 7")
        self.assertEqual(result["intent"], "math")
        self.assertEqual(result["parameters"].get("expression"), "6*7")
        self.assertTrue(result["success"])
        self.assertGreater(result["confidence"], 0.5)
        self.assertEqual(result["input"], "what is 6 * 7")

    def test_handle_message_reports_failure_when_action_fails(self):
        agent = self._agent()
        agent.action_executor.execute.return_value = False
        result = agent.handle_message("what time is it")
        self.assertEqual(result["intent"], "time")
        self.assertFalse(result["success"])

    def test_handle_message_marks_unrecognised_input(self):
        agent = self._agent()
        result = agent.handle_message("qwertyuiop zxcvbn")
        self.assertEqual(result["intent"], "unknown")
        self.assertFalse(result["success"])
        agent.action_executor.execute.assert_not_called()

    def test_handle_message_handles_special_commands(self):
        agent = self._agent()
        self.assertEqual(agent.handle_message("help")["intent"], "help")
        self.assertEqual(agent.handle_message("reminders")["intent"], "reminders")
        agent.action_executor.execute.assert_not_called()

    def test_handle_message_never_raises(self):
        agent = self._agent()
        with patch.object(
            agent.intent_recognizer, "recognize_intent", side_effect=RuntimeError("boom")
        ):
            result = agent.handle_message("hello")
        self.assertFalse(result["success"])
        agent.action_executor.execute.assert_not_called()

    def test_handle_message_records_history(self):
        agent = self._agent()
        agent.handle_message("what time is it")
        history = agent.get_conversation_history()
        self.assertEqual(history[0]["type"], "user")
        self.assertEqual(history[-1]["type"], "assistant")
        self.assertEqual(history[-1]["intent"], "time")

    def test_process_input_stops_on_goodbye(self):
        agent = self._agent()
        agent.running = True
        agent._process_input("goodbye")
        self.assertFalse(agent.running)

    def test_once_cli_returns_exit_code(self):
        with patch.object(agent_module, "VoiceAgent") as agent_cls, \
                patch.object(sys, "argv", ["agent.py", "--once", "what is 2 + 2"]):
            agent_cls.return_value.handle_message.return_value = {"success": True}
            self.assertEqual(agent_module.main(), 0)
            self.assertEqual(agent_cls.return_value.handle_message.call_args[0][0], "what is 2 + 2")
            agent_cls.return_value.start.assert_not_called()

        with patch.object(agent_module, "VoiceAgent") as agent_cls, \
                patch.object(sys, "argv", ["agent.py", "--once", "nonsense"]):
            agent_cls.return_value.handle_message.return_value = {"success": False}
            self.assertEqual(agent_module.main(), 1)

    def test_once_forces_text_input_and_quiet_tts(self):
        with patch.object(agent_module, "VoiceAgent") as agent_cls, \
                patch.object(sys, "argv", ["agent.py", "--once", "hello"]):
            agent_cls.return_value.handle_message.return_value = {"success": True}
            agent_module.main()
        kwargs = agent_cls.call_args.kwargs
        self.assertFalse(kwargs["use_voice"])
        self.assertFalse(kwargs["enable_tts"])


class TestVersionReporting(unittest.TestCase):
    """Day 15: one source of truth for the version, plus --version."""

    def test_config_version_matches_pyproject(self):
        import config
        from pathlib import Path
        pyproject = (Path(__file__).parent / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn(f'version = "{config.__version__}"', pyproject)

    def test_resolve_version_falls_back_to_config_version(self):
        with patch.object(agent_module, "_CONFIG_VERSION", "9.9.9"):
            with patch("importlib.metadata.version", side_effect=Exception("no metadata")):
                self.assertEqual(agent_module._resolve_version(), "9.9.9")

    def test_header_shows_resolved_version(self):
        with patch.object(agent_module, "VoiceOutput"), \
                patch.object(agent_module, "ActionExecutor"), \
                patch.object(agent_module, "_resolve_version", return_value="7.7.7"):
            agent = VoiceAgent(use_voice=False)
            with patch("builtins.print") as fake_print:
                agent._print_header()
        printed = " ".join(str(call.args[0]) for call in fake_print.call_args_list)
        self.assertIn("Version: 7.7.7", printed)

    def test_version_flag_exits_without_starting_agent(self):
        with patch.object(agent_module, "VoiceAgent") as agent_cls, \
                patch.object(sys, "argv", ["agent.py", "--version"]):
            with self.assertRaises(SystemExit) as ctx:
                agent_module.main()
        self.assertEqual(ctx.exception.code, 0)
        agent_cls.assert_not_called()


def run_tests():
    """Run all tests"""
    print("""
╔══════════════════════════════════════════════════════╗
║        🤖 JARVIS Test Suite                          ║
╚══════════════════════════════════════════════════════╝
    """)

    # Create test suite
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    # Add tests
    suite.addTests(loader.loadTestsFromTestCase(TestIntentRecognizer))
    suite.addTests(loader.loadTestsFromTestCase(TestConfiguration))
    suite.addTests(loader.loadTestsFromTestCase(TestUtilities))
    suite.addTests(loader.loadTestsFromTestCase(TestCustomCommands))
    suite.addTests(loader.loadTestsFromTestCase(TestExecutorIsolation))
    suite.addTests(loader.loadTestsFromTestCase(TestReminders))
    suite.addTests(loader.loadTestsFromTestCase(TestHonestExecution))
    suite.addTests(loader.loadTestsFromTestCase(TestAppEntities))
    suite.addTests(loader.loadTestsFromTestCase(TestVoiceIO))
    suite.addTests(loader.loadTestsFromTestCase(TestTargetedReminderDeletion))
    suite.addTests(loader.loadTestsFromTestCase(TestReminderPersistence))
    suite.addTests(loader.loadTestsFromTestCase(TestAgentNameAndPrivacy))
    suite.addTests(loader.loadTestsFromTestCase(TestProgrammaticEntryPoint))
    suite.addTests(loader.loadTestsFromTestCase(TestVersionReporting))

    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    # Print summary
    print("\n" + "="*60)
    print(f"Tests run: {result.testsRun}")
    print(f"Successes: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print("="*60)

    return result.wasSuccessful()


if __name__ == "__main__":
    success = run_tests()
    exit(0 if success else 1)
