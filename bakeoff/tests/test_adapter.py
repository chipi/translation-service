import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import adapter  # noqa: E402
import rules  # noqa: E402


class TranslateGemmaPrompt(unittest.TestCase):
    def test_byte_identical_to_the_pipelines_pinned_prompt(self):
        """podcast_scraper 66fab515 tests/unit/podcast_scraper/translation/test_gemma_translate_provider.py:154-164."""
        got = adapter.render_translategemma({"lang": "es", "sentences": ["Hola mundo."]})
        self.assertEqual(got, (
            "<start_of_turn>user\n"
            "You are a professional Spanish (es) to English (en) translator. Your goal is to "
            "accurately convey the meaning and nuances of the original Spanish text while "
            "adhering to English grammar, vocabulary, and cultural sensitivities.\n"
            "Produce only the English translation, without any additional explanations or "
            "commentary. Please translate the following Spanish text into English:\n\n\n"
            "Hola mundo.<end_of_turn>\n"
            "<start_of_turn>model\n"
        ))

    def test_a_multi_sentence_unit_is_numbered(self):
        got = adapter.render_translategemma({"lang": "de", "sentences": ["Eins.", "Zwei."], "context": ["Null."]})
        self.assertIn("1. Null.\n2. Eins.\n3. Zwei.<end_of_turn>", got)


class Rules(unittest.TestCase):
    def test_aligned_output_passes_and_drops_context(self):
        r = rules.check_unit(["Uno.", "Dos."], ["Cero."], "1. Zero.\n2. One.\n3. Two.")
        self.assertIsNone(r["failure"])
        self.assertEqual(r["english"], ["One.", "Two."])

    def test_wrong_line_count_fails(self):
        r = rules.check_unit(["Uno.", "Dos."], None, "1. One and two.")
        self.assertFalse(r["aligned"])
        self.assertIn("line count", r["failure"])

    def test_commentary_fails(self):
        r = rules.check_unit(["Mmm."], None, "Okay, I understand. I will translate any text you provide.")
        self.assertIsNotNone(r["failure"])

    def test_truncation_fails(self):
        src = "Esta es una frase bastante larga que no puede traducirse en dos palabras."
        self.assertIn("truncated", rules.check_unit([src], None, "This.")["failure"])


class Score(unittest.TestCase):
    def test_flores_item_scores_rules_and_chrf(self):
        item = json.dumps({"lang": "es", "sentences": ["Hola mundo."]})
        m = adapter.score("Hello world, how are you?", json.dumps({"english": "Hello world, how are you?"}), item)
        self.assertEqual(m["rules_pass"], 1.0)
        self.assertEqual(round(m["chrf"]), 100)
        self.assertEqual(m["english"], 1.0)

    def test_untranslated_output_is_not_english(self):
        item = json.dumps({"lang": "de", "sentences": ["Das hat dazu geführt, dass mir alles egal war."]})
        m = adapter.score("Das hat dazu geführt, dass mir alles egal war.", None, item)
        self.assertEqual(m["english"], 0.0)

    def test_packed_unit_scores_per_line(self):
        """A swap of two lines keeps the joined text's characters but loses on every line."""
        item = json.dumps({"lang": "es", "sentences": ["Uno es aquí.", "Dos es allí."]})
        ref = json.dumps({"english": "One is here. Two is there.", "lines": ["One is here.", "Two is there."]})
        right = adapter.score("1. One is here.\n2. Two is there.", ref, item)["chrf"]
        swapped = adapter.score("1. Two is there.\n2. One is here.", ref, item)["chrf"]
        self.assertEqual(round(right), 100)
        self.assertLess(swapped, 50)


class CandidatePrompts(unittest.TestCase):
    """The model cards' prompts (MiLMMT a27dbbb, LMT-60 c77b9bf), filled with the unit as the pipeline sends it."""

    def test_milmmt_matches_its_card(self):
        item = {"lang": "it", "sentences": ["Ciao a tutti."]}
        got = adapter._prompt("milmmt_v1.txt").format(source_name="Italian", text=adapter.unit_text(item))
        self.assertEqual(got, "Translate this from Italian to English:\nItalian: Ciao a tutti.\nEnglish:")

    def test_lmt_matches_its_card(self):
        item = {"lang": "de", "sentences": ["Guten Morgen.", "Wie geht's?"]}
        got = adapter._prompt("lmt_v1.txt").format(source_name="German", text=adapter.unit_text(item))
        self.assertTrue(got.startswith("Translate the following text from German into English:\nGerman: "))
        self.assertIn(rules.numbered_source(item["sentences"], []), got)
        self.assertTrue(got.endswith("\nEnglish:"))


if __name__ == "__main__":
    unittest.main()
