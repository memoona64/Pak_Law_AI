"""Detects which of English / Urdu script / Roman Urdu a query was written
in, so generation.py can give Gemini an explicit, unambiguous instruction
for which one to answer in — instead of relying on the model to infer it
correctly from a short, possibly ambiguous query on its own, which was
observed to be inconsistent for Roman Urdu (sometimes answered in Urdu
script or English instead).

This is independent from query_normalizer.py, which rewrites a query into
English legal search terms for retrieval matching — a different concern
that happens to also need to tell Roman Urdu apart from English, but never
reports that classification back to anything else.
"""

import re

URDU_SCRIPT_PATTERN = re.compile(r"[؀-ۿ]")

# Common Roman Urdu function words - enough to catch typical phrasing
# without needing a real language-ID model. Mirrors backend/utils/
# detectLanguage.js's word list (kept in sync by hand, not shared code,
# since one is Python and the other Node).
#
# Words that are ALSO ordinary English words are deliberately left out:
# "the" (Roman Urdu for "were") and "main" (Roman Urdu for "I"/"in") made
# plain English questions like "What are the grounds for khula?" get
# answered in Roman Urdu.
ROMAN_URDU_WORDS = {
    "kya", "hai", "hain", "nahi", "nahin", "kar", "kaise", "mera", "meri",
    "mujhe", "kyun", "raha", "rahi", "rahe", "karna", "chahta", "chahti",
    "diya", "gaya", "wala", "wali", "ka", "ki", "ke", "ko", "se",
    "hoon", "tha", "thi", "aur", "liye", "sakta", "sakti", "kaha",
}

# Common English function words. A question with MORE of these than Roman
# Urdu words counts as English, so one Urdu-looking word inside an English
# sentence can't flip the whole answer into Roman Urdu.
#
# Short words that Roman Urdu also uses are deliberately left out:
# "is" (this), "me" (in), "to" (then), "a", "i" - otherwise a Roman Urdu
# question like "Is me kya saza hai?" would be counted as English.
ENGLISH_WORDS = {
    "what", "are", "the", "an", "of", "for", "in", "on",
    "can", "how", "do", "does", "my", "if", "and", "or", "this",
    "that", "with", "under", "who", "when", "where", "why", "which", "be",
    "will", "should", "there", "it", "you", "about", "without", "not",
}

WORD_PATTERN = re.compile(r"[a-z]+")


# Guesses whether a question is in Urdu script, Roman Urdu or English.
def detect_language(text: str) -> str:
    """Return "ur" (Urdu script), "roman_ur" (Roman Urdu), or "en" (default)."""
    value = text or ""
    if URDU_SCRIPT_PATTERN.search(value):
        return "ur"

    words = WORD_PATTERN.findall(value.lower())
    if not words:
        return "en"

    roman_urdu_hits = sum(1 for word in words if word in ROMAN_URDU_WORDS)
    english_hits = sum(1 for word in words if word in ENGLISH_WORDS)

    # Roman Urdu needs both: enough Urdu words overall (15%), and at least as
    # many of them as English words (a tie goes to Roman Urdu).
    if roman_urdu_hits / len(words) >= 0.15 and roman_urdu_hits >= english_hits:
        return "roman_ur"

    return "en"


# One explicit, unambiguous directive per detected language, prepended to
# every generation prompt so the model doesn't have to infer the right
# language/script purely from a short or ambiguous query on its own.
LANGUAGE_DIRECTIVES = {
    "ur": (
        "IMPORTANT: The user's question below is written in Urdu script. "
        "Your entire answer MUST be in Urdu script too. Do not switch to "
        "English or Roman Urdu."
    ),
    "roman_ur": (
        "IMPORTANT: The user's question below is written in Roman Urdu "
        "(Urdu words spelled in Latin/English letters, e.g. 'kya', "
        "'nahi', 'mera'). Your entire answer MUST also be in Roman Urdu, "
        "using the same Latin-letter spelling style. Do not switch to "
        "Urdu script or English."
    ),
    "en": (
        "IMPORTANT: The user's question below is written in English. "
        "Your entire answer MUST be in English."
    ),
}


# Returns the "answer in this language" instruction that goes to Gemini.
def language_directive(text: str) -> str:
    """The directive line to prepend for whatever language `text` is in."""
    return LANGUAGE_DIRECTIVES[detect_language(text)]
