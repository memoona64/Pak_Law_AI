// A rough guess at what language a query was typed in, used only to label
// entries on the live-usage dashboard. Nothing in retrieval or generation
// depends on this — FastAPI's own query_normalizer.js does the real,
// authoritative language handling, but it never reports back a language
// label, so this exists purely so the dashboard has something to group by.
// Not authoritative: a short or ambiguous query can easily guess wrong.

const URDU_SCRIPT_PATTERN = /[؀-ۿ]/;

// Common Roman Urdu function words - enough to catch typical phrasing
// without needing a real language-ID model. Kept in sync by hand with
// fastapi_app/language.py. Words that are also ordinary English words
// ("the", "main") are deliberately left out.
const ROMAN_URDU_WORDS = [
  'kya', 'hai', 'hain', 'nahi', 'nahin', 'kar', 'kaise', 'mera', 'meri',
  'mujhe', 'kyun', 'raha', 'rahi', 'rahe', 'karna', 'chahta', 'chahti',
  'diya', 'gaya', 'wala', 'wali', 'ka', 'ki', 'ke', 'ko', 'se',
  'hoon', 'tha', 'thi', 'aur', 'liye', 'sakta', 'sakti', 'kaha',
];

// Common English function words. Text with MORE of these than Roman Urdu
// words counts as English. Short words Roman Urdu also uses ("is", "me",
// "to", "a", "i") are deliberately left out.
const ENGLISH_WORDS = [
  'what', 'are', 'the', 'an', 'of', 'for', 'in', 'on',
  'can', 'how', 'do', 'does', 'my', 'if', 'and', 'or', 'this',
  'that', 'with', 'under', 'who', 'when', 'where', 'why', 'which', 'be',
  'will', 'should', 'there', 'it', 'you', 'about', 'without', 'not',
];

// Guesses "ur" (Urdu script), "roman_ur" (Roman Urdu), or "en" (default)
// from raw query text.
function detectLanguage(text) {
  const value = String(text || '');
  if (URDU_SCRIPT_PATTERN.test(value)) {
    return 'ur';
  }
  const words = value.toLowerCase().match(/[a-z]+/g) || [];
  if (words.length === 0) {
    return 'en';
  }
  const romanUrduHits = words.filter((word) => ROMAN_URDU_WORDS.includes(word)).length;
  const englishHits = words.filter((word) => ENGLISH_WORDS.includes(word)).length;
  // A tie between Roman Urdu and English words goes to Roman Urdu.
  if (romanUrduHits / words.length >= 0.15 && romanUrduHits >= englishHits) {
    return 'roman_ur';
  }
  return 'en';
}

module.exports = { detectLanguage };
