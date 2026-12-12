"""Regression checks for the citation retry in fastapi_app/main.py's /rag/query.

If Gemini's first answer cites a section that isn't in the retrieved law (seen
for real: "Section 1A" in a theft answer), the endpoint should ask Gemini once
more, naming the bad citation, and only withhold the answer if the retry is
still wrong. Search and Gemini are both replaced with fakes, so this never
loads models or touches the network.
"""

import unittest

from fastapi.testclient import TestClient

from fastapi_app import generation, main

# One retrieved source: PPC Section 379 (punishment for theft).
FAKE_CHUNKS = [
    {
        "id": "ppc-379",
        "text": "379. Punishment for theft. Whoever commits theft shall be punished...",
        "metadata": {"act": "Pakistan Penal Code", "section": "379"},
    }
]

GOOD_ANSWER = "Under Section 379, theft is punishable with imprisonment."
BAD_ANSWER = "Under Section 379 and Section 1A, theft is punishable with imprisonment."


class CitationRetryTests(unittest.TestCase):
    # Swaps in a fake search that always finds PPC 379.
    def setUp(self):
        self.original_search = main.search_service.search
        self.original_generate = main.generate_answer
        # Pretend search always finds the one PPC 379 source.
        main.search_service.search = lambda **kwargs: (list(FAKE_CHUNKS), {}, None)
        self.calls = []  # what each fake Gemini call was asked to avoid
        # Not used as a context manager, so the real startup (model loading) never runs.
        self.client = TestClient(main.app)

    # Puts the real search and Gemini functions back after each test.
    def tearDown(self):
        main.search_service.search = self.original_search
        main.generate_answer = self.original_generate

    # Builds a fake Gemini that returns the given answers in order.
    def fake_gemini(self, *answers):
        replies = list(answers)

        # Records what it was asked to avoid, then returns the next prepared answer.
        def fake_generate_answer(query, chunks, citations_to_avoid=None):
            self.calls.append(citations_to_avoid)
            return replies.pop(0)

        main.generate_answer = fake_generate_answer

    # Sends the theft question to the endpoint and returns the JSON reply.
    def ask(self):
        return self.client.post("/rag/query", json={"query": "What is the punishment for theft?"}).json()

    # A correct first answer is shown as-is, with no retry.
    def test_a_correct_first_answer_is_shown_without_any_retry(self):
        self.fake_gemini(GOOD_ANSWER)
        body = self.ask()
        self.assertEqual(body["answer"], GOOD_ANSWER)
        self.assertFalse(body["verifier_blocked"])
        self.assertEqual(self.calls, [None])

    # A wrong first answer gets one retry naming the bad citation, and the fixed answer is shown.
    def test_a_bad_citation_triggers_one_retry_naming_it_and_the_fixed_answer_is_shown(self):
        self.fake_gemini(BAD_ANSWER, GOOD_ANSWER)
        body = self.ask()
        self.assertEqual(body["answer"], GOOD_ANSWER)
        self.assertFalse(body["verifier_blocked"])
        self.assertEqual(self.calls, [None, ["section 1A"]])

    # Two wrong answers in a row: the answer is withheld, with no third attempt.
    def test_the_answer_is_still_withheld_if_the_retry_is_also_wrong(self):
        self.fake_gemini(BAD_ANSWER, BAD_ANSWER)
        body = self.ask()
        self.assertIn("withheld", body["answer"])
        self.assertTrue(body["verifier_blocked"])
        self.assertEqual(len(self.calls), 2)  # exactly one retry, never more

    # If the retry can't reach Gemini, its "not available" text must not count as a passing answer.
    def test_a_failed_retry_keeps_the_answer_blocked(self):
        self.fake_gemini(BAD_ANSWER, generation.GENERATION_UNAVAILABLE_MESSAGE)
        body = self.ask()
        self.assertIn("withheld", body["answer"])
        self.assertTrue(body["verifier_blocked"])
        self.assertFalse(body["citations_verified"])


class RetryPromptTests(unittest.TestCase):
    # Remembers the real Gemini call so tearDown can restore it.
    def setUp(self):
        self.original_generate = generation._generate

    # Puts the real Gemini call back after each test.
    def tearDown(self):
        generation._generate = self.original_generate

    # Captures the prompt that would have gone to Gemini.
    def prompt_for(self, citations_to_avoid):
        captured = {}

        # Saves the prompt instead of sending it to Gemini.
        def fake_generate(prompt, config):
            captured["prompt"] = prompt
            return "ok"

        generation._generate = fake_generate
        generation.generate_answer("What is the punishment for theft?", FAKE_CHUNKS, citations_to_avoid)
        return captured["prompt"]

    # The retry prompt tells Gemini exactly which citation to leave out.
    def test_retry_prompt_names_the_bad_citation(self):
        prompt = self.prompt_for(["section 1A"])
        self.assertIn("CORRECTION", prompt)
        self.assertIn("section 1A", prompt)

    # The first attempt goes to Gemini with no correction attached.
    def test_first_attempt_prompt_has_no_correction(self):
        self.assertNotIn("CORRECTION", self.prompt_for(None))


if __name__ == "__main__":
    unittest.main(verbosity=2)
