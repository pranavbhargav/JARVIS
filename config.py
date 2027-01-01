"""
JARVIS Voice Agent - Configuration
Defines all commands and intents the agent can understand
"""

# Single source of truth for the version, kept in sync with
# pyproject.toml's [project] version. agent.py falls back to the
# installed package metadata when it is available.
__version__ = "2.0.0"

COMMANDS = {
    "greeting": {
        "keywords": [
            "hello",
            "hi",
            "hey",
            "greetings",
            "how are you",
            "how are you doing",
            "what's up",
            "whats up"
        ],
        "responses": [
            "Hello! I'm JARVIS. How can I assist you?",
            "Hi there! What would you like to talk about?",
            "Hey! I'm here to help."
        ],
        "action": "respond"
    },
    "thanks": {
        "keywords": ["thank you", "thanks", "thanks a lot", "thank you so much"],
        "responses": [
            "You're welcome!",
            "Glad I could help.",
            "Anytime!"
        ],
        "action": "respond"
    },
    "joke": {
        "keywords": ["tell me a joke", "joke", "make me laugh", "say something funny"],
        "responses": ["Sure, here's one:"],
        "action": "tell_joke"
    },
    "math": {
        # Only fires when the utterance actually carries an arithmetic
        # expression (see IntentRecognizer._extract_math_expression);
        # "what is" alone is too generic to own an intent.
        "keywords": [
            "calculate", "compute", "what is", "what's", "whats",
            "how much is", "solve"
        ],
        "responses": ["The answer is {data}."],
        "action": "calculate"
    },
    "time": {
        "keywords": [
            "time", "what time", "what time is it", "current time",
            "tell me time", "tell me the time"
        ],
        "responses": ["The current time is {data}"],
        "action": "get_time"
    },
    "weather": {
        "keywords": [
            "weather", "temperature", "what's the weather", "whats the weather",
            "what is the weather", "how is the weather", "how is weather",
            "tell me the weather", "what's the temperature"
        ],
        "responses": ["The weather information is {data}"],
        "action": "get_weather"
    },
    "date": {
        # NOTE: no bare "today" keyword. It made any sentence containing
        # "today" ("is it raining today?") score 1.0 for the date intent.
        # Phrase forms cover the legitimate ways of asking for the date.
        "keywords": [
            "date", "what date", "what is the date", "current date",
            "today's date", "what day is it"
        ],
        "responses": ["Today's date is {data}"],
        "action": "get_date"
    },
    "reminder": {
        "keywords": [
            "remind", "remind me", "set reminder", "set a reminder",
            "remember", "reminder"
        ],
        "responses": ["Reminder set: {data}"],
        "action": "set_reminder"
    },
    "show_reminders": {
        "keywords": [
            "show reminders", "show me my reminders", "show my reminders",
            "list reminders", "what are my reminders"
        ],
        "responses": ["{data}"],
        "action": "show_reminders"
    },
    "clear_reminders": {
        "keywords": [
            "clear reminders", "clear all reminders", "clear my reminders",
            "delete reminders", "remove reminders", "delete all reminders"
        ],
        "responses": ["{data}"],
        "action": "clear_reminders"
    },
    "delete_reminder": {
        # Singular, targeted deletion ("delete reminder 2") — distinct from
        # the plural "clear reminders" intent that removes everything.
        "keywords": [
            "delete reminder", "remove reminder", "clear reminder",
            "delete a reminder", "remove a reminder", "delete reminder number",
            "remove reminder number"
        ],
        "responses": ["{data}"],
        "action": "delete_reminder"
    },
    "open_app": {
        # NOTE: no bare "start" keyword ("start the meeting" was being
        # routed to open_app with no application).
        "keywords": ["open", "launch"],
        "responses": ["Opening {data}."],
        "action": "open_application"
    },
    "search": {
        "keywords": [
            "search", "search for", "search the web for", "find",
            "find information about", "find information on",
            "look up", "look for"
        ],
        "responses": ["Searching for {data}."],
        "action": "search_web"
    },
    "goodbye": {
        "keywords": ["bye", "goodbye", "exit", "quit", "see you", "talk later"],
        "responses": [
            "Goodbye! Have a great day!",
            "See you later!",
            "Bye! Take care!"
        ],
        "action": "exit"
    }
}

# Confidence threshold for intent matching
CONFIDENCE_THRESHOLD = 0.75

# Speech recognition settings
SPEECH_RECOGNITION = {
    "language": "en-US",
    "timeout": 10,
    "phrase_time_limit": 15
}

# Text-to-speech settings
TEXT_TO_SPEECH = {
    "rate": 150,
    "volume": 0.9
}
