"""Regression checks for fastapi_app/language.py - the language guess that
tells generation.py which language/script to answer in. No network."""

import unittest

from fastapi_app.language import detect_language, language_directive


class DetectLanguageTests(unittest.TestCase):
    def test_urdu_script_is_detected_regardless_of_latin_characters_mixed_in(self):
        self.assertEqual(detect_language("FIR کیسے درج کروائیں؟"), "ur")

    def test_roman_urdu_is_detected_from_common_function_words(self):
        self.assertEqual(detect_language("police FIR darj nahi kar rahi hai"), "roman_ur")
        self.assertEqual(detect_language("mujhe khula kaise mil sakta hai"), "roman_ur")

    def test_plain_english_is_detected_as_english(self):
        self.assertEqual(detect_language("What does Section 154 CrPC say about FIRs?"), "en")

    def test_empty_or_missing_text_defaults_to_english(self):
        self.assertEqual(detect_language(""), "en")
        self.assertEqual(detect_language(None), "en")

    def test_a_single_incidental_roman_urdu_like_word_does_not_flip_english(self):
        self.assertEqual(detect_language("Is there a case called State ka versus someone"), "en")

    # "the" and "main" are English words too - they used to flip these to Roman Urdu.
    def test_english_words_that_look_like_roman_urdu_do_not_flip_english(self):
        self.assertEqual(detect_language("What are the grounds for khula?"), "en")
        self.assertEqual(detect_language("What is the main punishment for theft?"), "en")
        self.assertEqual(detect_language("Can my wife get khula without the husband?"), "en")

    # Words Roman Urdu shares with English ("is" = this, "me" = in, "to" = then) must not count as English.
    def test_roman_urdu_using_words_that_are_also_english_stays_roman_urdu(self):
        self.assertEqual(detect_language("Is me kya saza hai?"), "roman_ur")
        self.assertEqual(detect_language("mujhe to nahi pata"), "roman_ur")

    # A Roman Urdu question with a few English legal words mixed in is still Roman Urdu.
    def test_roman_urdu_with_some_english_legal_words_stays_roman_urdu(self):
        self.assertEqual(detect_language("khula ka tareeqa kya hai"), "roman_ur")
        self.assertEqual(
            detect_language("mera landlord mujhe ghar se nikal raha hai, is this legal?"),
            "roman_ur",
        )
        self.assertEqual(
            detect_language("Kya talaq ke baad bachon ki custody maa ko milti hai?"),
            "roman_ur",
        )


class LanguageDirectiveTests(unittest.TestCase):
    def test_urdu_directive_explicitly_forbids_switching_language(self):
        directive = language_directive("FIR کیسے درج کروائیں؟")
        self.assertIn("Urdu script", directive)
        self.assertIn("MUST", directive)

    def test_roman_urdu_directive_explicitly_names_roman_urdu(self):
        directive = language_directive("mera FIR darj nahi ho raha")
        self.assertIn("Roman Urdu", directive)

    def test_english_directive_is_returned_for_english_text(self):
        directive = language_directive("What is Section 302?")
        self.assertIn("English", directive)

    # The exact question that was wrongly answered in Roman Urdu now gets the English instruction.
    def test_the_khula_question_that_was_answered_in_roman_urdu_now_gets_english(self):
        directive = language_directive("What are the grounds for khula?")
        self.assertIn("written in English", directive)


if __name__ == "__main__":
    unittest.main(verbosity=2)
