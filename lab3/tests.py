import unittest
from pathlib import Path

from pda import WordError, format_pda, format_run, parse_program, tokenize_word

EXAMPLES = Path(__file__).with_name("examples")


def load(name):
    text = (EXAMPLES / name).read_text(encoding="utf-8")
    return parse_program(text)


def check(program, text, trace=False):
    word = tokenize_word(text, program.pda.input_alphabet)
    return program.pda.run(word, trace=trace)


def program_from(body):
    header = (
        "states q0 q1\n"
        "alphabet a b\n"
        "stack Z a b\n"
        "start q0\n"
        "stack-start Z\n"
        "accepting q1\n"
        "transitions\n"
    )
    return parse_program(header + body + "\nstrings\na\n")


class AnBnTest(unittest.TestCase):
    def setUp(self):
        self.program = load("anbn.txt")

    def test_accepts(self):
        for word in ("eps", "01", "0011", "000111"):
            with self.subTest(word=word):
                self.assertTrue(check(self.program, word).accepted)

    def test_rejects(self):
        for word in ("1", "10", "001", "011", "001101", "0101"):
            with self.subTest(word=word):
                self.assertFalse(check(self.program, word).accepted)

    def test_empty_word_accepted(self):
        default = self.program.pda.run((), trace=False)
        self.assertTrue(default.accepted)
        self.assertEqual(default.final.stack, ("Z",))

    def test_reason_when_stack_is_empty(self):
        result = check(self.program, "001101")
        self.assertFalse(result.accepted)
        self.assertIn("магазин пуст", result.reason)
        self.assertIn("01", result.reason)

    def test_trace_matches_theory(self):
        result = check(self.program, "0011", trace=True)
        configurations = [
            (step.config.state, step.config.rest, step.config.stack)
            for step in result.trace
        ]
        self.assertEqual(configurations[0], ("q0", ("0", "0", "1", "1"), ("Z",)))
        self.assertIn(("q1", ("1",), ("0", "Z")), configurations)
        self.assertEqual(configurations[-1], ("q0", (), ()))

    def test_concatenated_replacement(self):
        move = self.program.pda.delta("q0", "0", "Z")
        self.assertEqual(move.target, "q0")
        self.assertEqual(move.replacement, ("0", "Z"))


class OtherExamplesTest(unittest.TestCase):
    def test_brackets(self):
        program = load("brackets.txt")
        for word in ("eps", "()", "[]", "([[]])", "()[]"):
            with self.subTest(word=word):
                self.assertTrue(check(program, word).accepted)
        for word in ("([)]", "(]", "((", ")("):
            with self.subTest(word=word):
                self.assertFalse(check(program, word).accepted)

    def test_brackets_no_transition_reason(self):
        result = check(load("brackets.txt"), "(]")
        self.assertIn("нет правила перехода", result.reason)

    def test_brackets_non_final_reason(self):
        result = check(load("brackets.txt"), "((")
        self.assertIn("не входит в множество конечных состояний", result.reason)

    def test_wcwr(self):
        program = load("wcwr.txt")
        for word in ("c", "aca", "abcba", "aabcbaa"):
            with self.subTest(word=word):
                self.assertTrue(check(program, word).accepted)
        for word in ("ac", "abca", "abccba"):
            with self.subTest(word=word):
                self.assertFalse(check(program, word).accepted)


class WordTest(unittest.TestCase):
    def test_compact_and_spaced_words(self):
        alphabet = {"a", "b"}
        self.assertEqual(tokenize_word("abba", alphabet), ("a", "b", "b", "a"))
        self.assertEqual(tokenize_word("a b b a", alphabet), ("a", "b", "b", "a"))
        self.assertEqual(tokenize_word("eps", alphabet), ())

    def test_multi_character_alphabet(self):
        alphabet = {"id", "+"}
        self.assertEqual(tokenize_word("id + id", alphabet), ("id", "+", "id"))

    def test_unknown_symbol(self):
        with self.assertRaises(WordError):
            tokenize_word("012", {"0", "1"})

    def test_run_reports_unknown_symbol(self):
        program = load("anbn.txt")
        result = program.pda.run(("0", "2"), trace=False)
        self.assertFalse(result.accepted)
        self.assertIn("не входит во входной алфавит", result.reason)


class DeterminismTest(unittest.TestCase):
    def test_duplicate_rule_is_rejected(self):
        text = (
            "states q0\n"
            "alphabet a\n"
            "stack Z\n"
            "start q0\n"
            "stack-start Z\n"
            "accepting q0\n"
            "transitions\n"
            "q0 a Z q0 Z\n"
            "q0 a Z q0 Z\n"
            "strings\na\n"
        )
        with self.assertRaisesRegex(ValueError, "повторное правило"):
            parse_program(text)

    def test_symbol_transition_has_priority_over_lambda(self):
        program = program_from(
            "q0 a Z q1 Z\n"
            "q0 eps Z q0 Z\n"
        )
        result = check(program, "a", trace=True)
        self.assertTrue(result.accepted)
        self.assertEqual(result.trace[1].symbol, "a")
        self.assertEqual(result.trace[1].target, "q1")

    def test_lambda_cycle_is_detected(self):
        program = program_from("q0 eps Z q0 Z\n")
        result = check(program, "a")
        self.assertFalse(result.accepted)
        self.assertIn("зацикливание", result.reason)


class FormatTest(unittest.TestCase):
    def test_format_pda(self):
        text = format_pda(load("anbn.txt").pda)
        self.assertIn("δ(q0, 0, Z)", text)
        self.assertIn("Примечание", text)

    def test_format_accepted_and_rejected(self):
        program = load("anbn.txt")
        accepted = program.pda.run(("0", "1"), trace=True)
        rejected = program.pda.run(("1", "0"), trace=True)
        self.assertIn("ПРИНЯТА", format_run(accepted))
        self.assertIn("Причина", format_run(rejected))
        self.assertNotIn("├─", format_run(rejected, show_trace=False))


if __name__ == "__main__":
    unittest.main()
