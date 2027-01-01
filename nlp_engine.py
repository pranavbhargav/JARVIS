"""
JARVIS Voice Agent - NLP Module
Handles natural language processing and intent recognition
"""

import re
import logging
from copy import deepcopy
from difflib import SequenceMatcher
from typing import Tuple, Dict, List, Any, Optional
from config import COMMANDS, CONFIDENCE_THRESHOLD

# Setup logging
logger = logging.getLogger(__name__)


# Words that map to arithmetic operators, longest phrase first.
_MATH_WORDS = [
    ("to the power of", "**"),
    ("multiplied by", "*"),
    ("divided by", "/"),
    ("plus", "+"),
    ("minus", "-"),
    ("times", "*"),
    ("over", "/"),
]
_MATH_RUN = re.compile(r"[0-9+\-*/%().]+")
_MATH_OPERATORS = set("+-*/%()")


def extract_math_expression(text: str) -> Optional[str]:
    """Return the arithmetic expression contained in ``text``, or None.

    Deterministic and symbolic: the text is normalised ("2 plus 2" ->
    "2 + 2"), then the longest run made only of digits, operators and
    parentheses that holds both a digit and an operator is returned.
    "what is the time" and "what's the weather" yield None, which is how
    the generic "what is" trigger is kept from hijacking other intents.
    """
    if not text or not any(ch.isdigit() for ch in text):
        return None

    # Pad operators with spaces so the operator token is separated from the
    # surrounding digits before word-based operators are substituted.
    normalized = re.sub(r"([+\-*/%^()])", r" \1 ", text.lower())
    for word, symbol in _MATH_WORDS:
        normalized = re.sub(rf"(?<![a-z]){re.escape(word)}(?![a-z])", f" {symbol} ", normalized)
    normalized = normalized.replace("^", "**")
    # Re-join operators with their operands: "2 + 2" -> "2+2", "( 3 + 4 )" -> "(3+4)".
    normalized = re.sub(r"\s*([+\-*/%()])\s*", r"\1", normalized)

    best = None
    for run in _MATH_RUN.findall(normalized):
        candidate = run.strip(" .")
        if not any(ch.isdigit() for ch in candidate):
            continue
        if not any(ch in _MATH_OPERATORS for ch in candidate):
            continue
        # A bare number in parentheses is not an expression worth answering.
        if not re.search(r"\d\s*[+\-*/%]", candidate) and not re.search(r"[+\-*/%]\s*\d", candidate):
            continue
        if candidate.count("(") != candidate.count(")"):
            continue
        if best is None or len(candidate) > len(best):
            best = candidate
    return best


class IntentRecognizer:
    """Recognizes user intent from text input using NLP techniques"""
    
    def __init__(self, commands: Optional[Dict[str, Any]] = None):
        """Initialize intent recognizer.

        Args:
            commands: Optional command table. When omitted, a private deep
                copy of ``config.COMMANDS`` is used so registering a custom
                command on one recognizer never leaks into other instances
                or into the global config. When supplied, the mapping is
                used as-is (shared ownership) — ``VoiceAgent`` passes its
                own table here so the recognizer and executor stay in sync
                when ``VoiceAgent.add_custom_command`` is called.
        """
        self.commands = commands if commands is not None else deepcopy(COMMANDS)
        logger.info(f"IntentRecognizer initialized with {len(self.commands)} commands")
    
    def extract_entities(self, text: str) -> Dict[str, List[str]]:
        """Extract entities from user text"""
        try:
            entities = {
                "app_names": self._extract_app_names(text),
                "time_references": self._extract_time_refs(text),
                "numbers": re.findall(r'\d+', text),
                "email_addresses": self._extract_emails(text),
                "urls": self._extract_urls(text)
            }
            logger.debug(f"Extracted entities: {entities}")
            return entities
        except Exception as e:
            logger.error(f"Error extracting entities: {e}")
            return {}
    
    # Alias phrase -> canonical app name. Canonical names must stay in
    # sync with ActionExecutor.APP_COMMANDS keys: every name returned
    # here must be openable there. ("browser"/"python"/"git" were removed
    # — the executor has no command for them, so they were recognised
    # and then guaranteed to fail with "I don't know how to open…".)
    _APP_ALIASES = {
        "notepad": "notepad",
        "calculator": "calculator",
        "chrome": "chrome",
        "firefox": "firefox",
        "vscode": "vscode",
        "visual studio code": "vscode",
        "vs code": "vscode",
        "terminal": "terminal",
        "spotify": "spotify",
        "vlc": "vlc",
    }

    def _extract_app_names(self, text: str) -> List[str]:
        """Extract application names from text, in utterance order.

        Matches whole words/phrases only (word boundaries), so
        "github" does not match "git" and "digital" does not either.
        Results are ordered by where they appear in the text, not by
        list order, and de-duplicated.
        """
        text_lower = text.lower()
        matches = []
        for alias, canonical in self._APP_ALIASES.items():
            match = re.search(rf"\b{re.escape(alias)}\b", text_lower)
            if match:
                matches.append((match.start(), canonical))
        matches.sort(key=lambda item: item[0])

        found = []
        for _, canonical in matches:
            if canonical not in found:
                found.append(canonical)
        return found
    
    def _extract_time_refs(self, text: str) -> List[str]:
        """Extract time references from text"""
        time_patterns = [
            r'\b(\d{1,2}:\d{2}\s*(?:am|pm|AM|PM)?)\b',
            r'\b(morning|afternoon|evening|night|noon|midnight)\b',
            r'\b(today|tomorrow|yesterday)\b',
            r'\b(\d{1,2}(?:st|nd|rd|th))\b'
        ]
        matches = []
        for pattern in time_patterns:
            matches.extend(re.findall(pattern, text, re.IGNORECASE))
        return matches
    
    def _extract_emails(self, text: str) -> List[str]:
        """Extract email addresses from text"""
        # NOTE: character class is [A-Za-z], not [A-Z|a-z] — the old
        # pattern treated "|" as a literal TLD character and matched
        # addresses like "a@b.c|d".
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b'
        return re.findall(email_pattern, text)
    
    def _extract_urls(self, text: str) -> List[str]:
        """Extract URLs from text"""
        url_pattern = r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\(\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+'
        return re.findall(url_pattern, text)
    
    def recognize_intent(self, user_text: str) -> Tuple[Optional[str], float, Dict[str, Any]]:
        """
        Recognize user intent from text
        
        Returns:
            Tuple of (intent_name, confidence, entities)
        """
        try:
            user_text_normalized = user_text.lower().strip()
            best_intent = None
            best_confidence = 0.0
            best_specificity = 0
            best_position = None

            logger.debug(f"Recognizing intent for: {user_text_normalized}")

            for intent_name, intent_config in self.commands.items():
                confidence = self._calculate_intent_confidence(
                    user_text_normalized,
                    intent_config["keywords"]
                )
                specificity = self._calculate_specificity(
                    user_text_normalized,
                    intent_config["keywords"]
                )
                position = self._first_match_position(
                    user_text_normalized,
                    intent_config["keywords"]
                )

                # "what is" / "what's" are generic phrases: the math intent
                # may only compete when the utterance really contains an
                # arithmetic expression.
                if intent_name == "math" and extract_math_expression(user_text) is None:
                    continue

                # Update best match if this is better. Tie-break order:
                # confidence, then specificity (longer phrases win), then
                # earliest match in the sentence — a command verb at the
                # start ("search for time...") should beat a noun later
                # in the sentence ("...time..."), instead of whichever
                # intent happens to come first in config order.
                if (
                    confidence > best_confidence
                    or (confidence == best_confidence and specificity > best_specificity)
                    or (
                        confidence == best_confidence
                        and specificity == best_specificity
                        and position is not None
                        and (best_position is None or position < best_position)
                    )
                ):
                    best_confidence = confidence
                    best_intent = intent_name
                    best_specificity = specificity
                    best_position = position
            
            if best_confidence >= CONFIDENCE_THRESHOLD:
                logger.info(
                    f"Intent recognized: {best_intent} "
                    f"(confidence: {best_confidence:.2f}, specificity: {best_specificity})"
                )
                return best_intent, best_confidence, self.extract_entities(user_text_normalized)
            
            logger.warning(
                f"No intent recognized above threshold. "
                f"Best: {best_intent} ({best_confidence:.2f})"
            )
            return None, 0.0, {}
        
        except Exception as e:
            logger.error(f"Error recognizing intent: {e}", exc_info=True)
            return None, 0.0, {}
    
    def _calculate_intent_confidence(self, text: str, keywords: List[str]) -> float:
        """Calculate confidence score for matching keywords"""
        try:
            max_similarity = 0.0
            text_lower = text.lower()
            text_tokens = set(re.findall(r"\w+", text_lower))
            
            for keyword in keywords:
                keyword_lower = keyword.lower()
                keyword_tokens = set(re.findall(r"\w+", keyword_lower))
                
                # String similarity
                string_similarity = SequenceMatcher(None, text_lower, keyword_lower).ratio()
                
                # Token similarity
                token_similarity = 0.0
                if keyword_tokens:
                    shared_tokens = text_tokens.intersection(keyword_tokens)
                    token_similarity = len(shared_tokens) / len(keyword_tokens)
                
                # Combine both
                similarity = max(string_similarity, token_similarity)
                max_similarity = max(max_similarity, similarity)
            
            return max_similarity
        
        except Exception as e:
            logger.error(f"Error calculating confidence: {e}")
            return 0.0
    
    def _first_match_position(self, text: str, keywords: List[str]) -> Optional[int]:
        """Return the earliest character offset where any keyword matches
        as a whole phrase, or None if no keyword matches exactly."""
        text_lower = text.lower()
        positions = []
        for keyword in keywords:
            match = re.search(rf"\b{re.escape(keyword.lower())}\b", text_lower)
            if match:
                positions.append(match.start())
        return min(positions) if positions else None

    def _calculate_specificity(self, text: str, keywords: List[str]) -> int:
        """Calculate how specific the intent match is based on keyword match size"""
        try:
            specificity = 0
            text_lower = text.lower()
            
            for keyword in keywords:
                keyword_lower = keyword.lower()
                # Use word boundaries for exact keyword matching
                if re.search(rf"\b{re.escape(keyword_lower)}\b", text_lower):
                    specificity += len(keyword_lower.split())
            
            return specificity
        
        except Exception as e:
            logger.error(f"Error calculating specificity: {e}")
            return 0
    
    # Trigger phrases for parameter extraction, longest-first so multi-word
    # triggers (e.g. "remind me to") are consumed whole instead of leaving
    # leftover filler words ("me to ...") in the extracted text.
    _REMINDER_TRIGGERS = [
        "set a reminder for", "set a reminder to", "set reminder for",
        "remind me to", "remind me about", "remind me", "remember to",
        "reminder", "remember", "remind",
    ]
    _SEARCH_TRIGGERS = [
        "search the web for", "look up", "look for", "search for",
        "find information about", "find information on", "search",
        "find", "lookup",
    ]
    # Spoken ordinals/cardinals accepted when selecting a reminder by ID.
    _NUMBER_WORDS = {
        "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
        "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
        "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
        "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    }
    # Trailing words that are not part of a place name.
    _WEATHER_FILLER = {
        "today", "now", "right", "please", "currently", "tomorrow",
        "outside", "there", "here",
    }

    def _extract_after_trigger(self, text: str, triggers: List[str]) -> Optional[str]:
        """Find the longest matching trigger phrase and return the text after it, trimmed."""
        text_lower = text.lower()
        for trigger in sorted(triggers, key=len, reverse=True):
            match = re.search(rf"\b{re.escape(trigger)}\b\s*", text_lower)
            if match:
                remainder = text[match.end():].strip()
                return remainder or None
        return None

    def extract_parameters(self, user_text: str, intent_name: str) -> Dict[str, Any]:
        """Extract specific parameters based on intent"""
        try:
            params = {}
            user_text_lower = user_text.lower()
            
            if intent_name == "open_app":
                entities = self.extract_entities(user_text_lower)
                if entities.get("app_names"):
                    params["app"] = entities["app_names"][0]
                    logger.debug(f"Extracted app parameter: {params['app']}")
            
            elif intent_name == "reminder":
                reminder_text = self._extract_after_trigger(user_text, self._REMINDER_TRIGGERS)
                if reminder_text:
                    params["reminder_text"] = reminder_text
                    logger.debug(f"Extracted reminder: {params['reminder_text']}")
            
            elif intent_name == "search":
                query = self._extract_after_trigger(user_text, self._SEARCH_TRIGGERS)
                if query:
                    params["query"] = query
                    logger.debug(f"Extracted search query: {params['query']}")

            elif intent_name == "weather":
                location = self._extract_weather_location(user_text)
                if location:
                    params["location"] = location
                    logger.debug(f"Extracted weather location: {location}")

            elif intent_name == "math":
                expression = extract_math_expression(user_text)
                if expression:
                    params["expression"] = expression
                    logger.debug(f"Extracted math expression: {expression}")

            elif intent_name == "delete_reminder":
                reminder_id = self._extract_reminder_id(user_text)
                if reminder_id is not None:
                    params["reminder_id"] = reminder_id
                    logger.debug(f"Extracted reminder ID: {reminder_id}")

            return params
        
        except Exception as e:
            logger.error(f"Error extracting parameters: {e}")
            return {}
    
    def _extract_reminder_id(self, text: str) -> Optional[int]:
        """Extract a reminder ID from a targeted-deletion request.

        Accepts digits ("delete reminder 3", "delete reminder #3",
        "remove reminder number 3") and spoken numbers/ordinals
        ("delete the second reminder"). Returns None when no ID is given.
        """
        match = re.search(r"(?:#|number\s*)?\b(\d+)\b", text, re.IGNORECASE)
        if match:
            return int(match.group(1))
        for word, value in self._NUMBER_WORDS.items():
            if re.search(rf"\b{word}\b", text, re.IGNORECASE):
                return value
        return None

    def _extract_weather_location(self, text: str) -> Optional[str]:
        """Extract an optional place name from a weather request.

        "what's the weather in New Delhi" -> "New Delhi". Returns None for
        location-less requests ("what's the weather"), which keeps the
        existing IP-based lookup behaviour.
        """
        stripped = text.strip().rstrip("?!. ").strip()
        match = re.search(
            r"\b(?:in|at|for)\s+([A-Za-z\u00C0-\u024F][A-Za-z\u00C0-\u024F .'\-]{0,39})$",
            stripped,
            re.IGNORECASE,
        )
        if not match:
            return None
        words = match.group(1).strip().split()
        while words and words[-1].lower() in self._WEATHER_FILLER:
            words.pop()
        location = " ".join(words).strip(" .,'-")
        if not location or location.lower() in {"the", "it", "weather"}:
            return None
        return location

    def get_supported_intents(self) -> List[str]:
        """Get list of all supported intents"""
        return list(self.commands.keys())
    
    def get_intent_info(self, intent_name: str) -> Optional[Dict[str, Any]]:
        """Get detailed information about a specific intent"""
        if intent_name in self.commands:
            return self.commands[intent_name]
        return None
