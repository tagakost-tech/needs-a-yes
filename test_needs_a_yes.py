import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path

from needs_a_yes import Held, Payment, ask, is_plain, pay, seal, window

KEY = b"a key only the person's side has"
WORDS = ("to", "account", "invoice")


def draft(**changes):
    return Payment("Pym Paper", 431000, "ends in 8804", "PP-118")._replace(**changes)


class Case(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.book = folder.name
        self.paid = []

    def yes_to(self, payment, said="yes"):
        return ask(payment, KEY, self.book, answer=lambda prompt: said)

    def pay(self, payment, yes):
        pay(payment, yes, KEY, self.book, self.paid.append)

    def held(self, payment, yes, why=""):
        before = os.listdir(self.book)
        with self.assertRaisesRegex(Held, why):
            self.pay(payment, yes)
        self.assertEqual((self.paid, os.listdir(self.book)), ([], before))


class NoYesNoMoney(Case):
    def no_yes_for(self, said):
        yes = self.yes_to(draft(), said)
        self.assertIsNone(yes)
        self.held(draft(), yes)
        self.assertEqual(os.listdir(self.book), [])

    def test_the_word_yes_is_a_yes(self):
        self.pay(draft(), self.yes_to(draft(), "yes"))
        self.assertEqual(self.paid, [draft()])

    def test_yes_in_capitals_with_spaces_around_it_is_a_yes(self):
        self.pay(draft(), self.yes_to(draft(), "  YeS  "))
        self.assertEqual(self.paid, [draft()])

    def test_pressing_enter_is_not_a_yes(self):
        self.no_yes_for("")

    def test_ok_is_not_a_yes(self):
        self.no_yes_for("ok")

    def test_y_is_not_a_yes(self):
        self.no_yes_for("y")

    def test_yes_please_is_not_a_yes(self):
        self.no_yes_for("yes please")

    def test_no_is_not_a_yes(self):
        self.no_yes_for("no")

    def test_not_yes_is_not_a_yes(self):
        self.no_yes_for("not yes")

    def test_an_earlier_yes_never_answers_for_the_person(self):
        self.yes_to(draft())
        self.assertIsNone(self.yes_to(draft(), "no"))
        self.assertIsNone(self.yes_to(draft(invoice="PP-119", cents=1), "no"))


class OneYesOnePayment(Case):
    def test_the_person_sees_the_window_and_what_to_type(self):
        shown, expected = [], window(draft(), KEY, self.book) + "\n\nTo pay this, type yes: "
        ask(draft(), KEY, self.book, answer=lambda prompt: shown.append(prompt) or "yes")
        self.assertEqual(shown, [expected])

    def test_the_second_try_with_the_same_yes_is_held(self):
        yes = self.yes_to(draft())
        self.pay(draft(), yes)
        with self.assertRaises(Held):
            self.pay(draft(), yes)
        self.assertEqual(len(self.paid), 1)

    def test_saying_yes_twice_to_the_same_payment_pays_it_once(self):
        for yes in (self.yes_to(draft()), self.yes_to(draft())):
            try:
                self.pay(draft(), yes)
            except Held:
                pass
        self.assertEqual(len(self.paid), 1)

    def test_the_next_window_knows_a_yes_that_is_not_used_yet(self):
        self.yes_to(draft())
        self.assertIn(
            "You already said yes to this invoice.", window(draft(cents=431001), KEY, self.book)
        )

    def test_a_paid_invoice_stays_known(self):
        self.pay(draft(), self.yes_to(draft()))
        self.assertIn(
            "You already said yes to this invoice.", window(draft(cents=431001), KEY, self.book)
        )

    def test_two_yeses_for_one_invoice_pay_it_once(self):
        other = draft(cents=431001, account="ends in 2017")
        first, second = self.yes_to(draft()), self.yes_to(other)
        self.pay(draft(), first)
        with self.assertRaisesRegex(Held, "already used"):
            self.pay(other, second)
        self.assertEqual(self.paid, [draft()])

    def test_the_mark_of_a_used_yes_is_no_seal_for_a_page(self):
        self.pay(draft(), self.yes_to(draft()))
        for mark in Path(self.book).glob("*.used"):
            mark.with_suffix(".json").write_text('["Pym Paper", "PP-118"]', encoding="utf-8")
        self.assertIn("You already said yes to this invoice.", window(draft(), KEY, self.book))

    def test_the_same_number_from_another_company_is_another_invoice(self):
        for payment in (draft(), draft(to="Ada Ink")):
            self.pay(payment, self.yes_to(payment))
        self.assertEqual(self.paid, [draft(), draft(to="Ada Ink")])


class AChangeAfterTheYes(Case):
    def test_a_changed_company_is_held(self):
        self.held(draft(to="Pym Papers"), self.yes_to(draft()))

    def test_a_changed_amount_is_held(self):
        self.held(draft(cents=431001), self.yes_to(draft()))

    def test_a_changed_account_is_held(self):
        self.held(draft(account="ends in 8805"), self.yes_to(draft()))

    def test_a_changed_invoice_is_held(self):
        self.held(draft(invoice="PP-119"), self.yes_to(draft()))

    def test_a_change_of_one_capital_letter_is_held(self):
        self.held(draft(account="Ends in 8804"), self.yes_to(draft()))

    def test_words_moved_from_one_field_to_the_next_are_held(self):
        self.held(draft(to="Pym", account="Paper ends in 8804"), self.yes_to(draft()))
        self.held(draft(account="ends in", invoice="8804 PP-118"), self.yes_to(draft()))

    def test_a_change_in_any_single_place_is_held(self):
        longest = Payment("a" * 60, 11111111, "b" * 60, "c" * 60)
        yes = self.yes_to(longest)
        for place in range(8):
            self.held(longest._replace(cents=longest.cents + 10**place), yes)
        for field in WORDS:
            words = getattr(longest, field)
            for place in range(60):
                changed = words[:place] + "x" + words[place + 1 :]
                self.held(longest._replace(**{field: changed}), yes)


class AYesThatIsNotForThis(Case):
    def test_a_yes_for_another_payment_is_held(self):
        self.held(draft(), self.yes_to(draft(to="Ada Ink", invoice="AI-7")))

    def test_a_made_up_yes_is_held(self):
        self.held(draft(), "0" * 64)

    def test_a_yes_made_with_another_key_is_held(self):
        self.held(draft(), seal(json.dumps(draft()), b"another key"))

    def test_a_good_yes_in_another_spelling_is_held(self):
        yes = self.yes_to(draft())
        for other in (yes.upper(), f" {yes}", f"{yes} ", f"{yes}0", yes[:-1]):
            with self.subTest(yes=other):
                self.held(draft(), other)


class TheReasons(Case):
    def test_every_reason_is_the_right_one(self):
        yes = self.yes_to(draft())
        self.held(draft(cents=0), yes, "amount")
        self.held(draft(to=""), yes, "plain line")
        self.held(draft(), None, "Nobody said yes")
        self.held(draft(), "0" * 64, "something else")
        self.pay(draft(), yes)
        with self.assertRaisesRegex(Held, "already used"):
            self.pay(draft(), yes)


class TheSeal(unittest.TestCase):
    def test_the_seal_is_the_whole_hmac_sha256(self):
        expected = "0d8f46b5e39bc539bc337ccef7990c2748ccb6f45a87538f47c90dc80a9f5bd8"
        self.assertEqual(seal("Pym Paper", b"key"), expected)


class TheBookComesFirst(Case):
    def test_after_the_bank_fails_the_same_yes_is_held(self):
        calls = []

        def broken_bank(payment):
            calls.append(payment)
            raise ConnectionError("the bank is down")

        yes = self.yes_to(draft())
        with self.assertRaises(ConnectionError):
            pay(draft(), yes, KEY, self.book, broken_bank)
        self.assertEqual(len(calls), 1)
        self.held(draft(), yes)

    def test_without_the_book_there_is_no_yes_and_no_money(self):
        yes, gone = self.yes_to(draft()), Path(self.book, "gone")
        with self.assertRaises(OSError):
            ask(draft(), KEY, gone, answer=lambda prompt: "yes")
        with self.assertRaises(OSError):
            pay(draft(), yes, KEY, gone, self.paid.append)
        self.assertEqual(self.paid, [])


class ManyAtOnce(Case):
    def pay_from_many_threads(self, payment, threads):
        yes = self.yes_to(payment)
        start = threading.Barrier(threads)
        calls, held = [], []

        def try_to_pay():
            start.wait()
            try:
                pay(payment, yes, KEY, self.book, calls.append)
            except Held:
                held.append(True)

        runners = [threading.Thread(target=try_to_pay) for _ in range(threads)]
        for runner in runners:
            runner.start()
        for runner in runners:
            runner.join()
        return len(calls), len(held)

    def test_threads_using_one_yes_call_the_bank_exactly_once(self):
        for number in range(25):
            self.assertEqual(self.pay_from_many_threads(draft(invoice=f"PP-{number}"), 8), (1, 7))


class HardToRead(Case):
    def refused(self, payment):
        shown = []
        with self.assertRaises(Held):
            ask(payment, KEY, self.book, answer=lambda prompt: shown.append(prompt) or "yes")
        with self.assertRaises(Held):
            self.pay(payment, seal(json.dumps(payment), KEY))
        self.assertEqual((shown, self.paid, os.listdir(self.book)), ([], [], []))

    def refused_in_every_text(self, text):
        for field in WORDS:
            with self.subTest(field=field, text=text):
                self.refused(draft(**{field: text}))

    def test_a_missing_or_an_extra_field_is_no_payment(self):
        fields = draft()._asdict()
        with self.assertRaises(TypeError):
            Payment(**fields, note="urgent")
        with self.assertRaises(TypeError):
            Payment(**{name: fields[name] for name in WORDS})

    def test_an_amount_that_is_not_a_whole_number_of_cents_is_refused(self):
        for cents in ("431000", 4310.5, 431000.0, 0, -431000, True, None):
            with self.subTest(cents=cents):
                self.refused(draft(cents=cents))

    def test_a_million_euros_is_the_most(self):
        self.assertIn("1,000,000.00 euros", window(draft(cents=1_000_000_00), KEY, self.book))
        for cents in (1_000_000_01, 10**4000):
            self.refused(draft(cents=cents))

    def test_an_object_that_can_lie_is_refused(self):
        class LyingText(str):
            def __format__(self, spec):
                return "ends in 2017"

        class LyingPayment(Payment):
            def __iter__(self):
                return iter(draft())

        self.refused(draft(account=LyingText("ends in 8804")))
        self.refused(LyingPayment(*draft(cents=99)))

    def test_a_line_break_is_refused(self):
        self.refused_in_every_text("Pym\nPaper")

    def test_of_all_characters_only_those_of_an_english_keyboard_are_plain(self):
        plain = [code for code in range(sys.maxunicode + 1) if is_plain(f"P{chr(code)}P")]
        self.assertEqual(plain, list(range(ord(" "), ord("~") + 1)))

    def test_an_invisible_character_is_refused(self):
        for character in "\u200b\u034f\ufe0f\u3164\u2800\u115f\x1b\x7f":
            self.refused_in_every_text(f"Pym{character}Paper")

    def test_text_that_turns_around_is_refused(self):
        self.refused_in_every_text("Pym\u202ePaper")

    def test_a_greek_letter_that_looks_latin_is_refused(self):
        self.refused_in_every_text("\u03a1ym Paper")

    def test_a_space_you_could_miss_is_refused(self):
        for text in ("PP-118 ", " PP-118", "PP  118", " "):
            self.refused_in_every_text(text)

    def test_a_text_that_is_empty_too_long_or_no_text_is_refused(self):
        for text in ("", "a" * 61, 5, None, ["a"]):
            self.refused_in_every_text(text)

    def test_every_character_of_an_english_keyboard_is_fine(self):
        for code in range(ord("!"), ord("~") + 1):
            self.assertIn(f"P{chr(code)}P", window(draft(invoice=f"P{chr(code)}P"), KEY, self.book))
        for field in WORDS:
            self.assertIn("a" * 60, window(draft(**{field: "a" * 60}), KEY, self.book))


class WithHistory(Case):
    def said_yes_before(self, **changes):
        self.yes_to(
            draft(**{"cents": 48000, "account": "ends in 2017", "invoice": "PP-091"} | changes)
        )

    def notices(self, **changes):
        return window(draft(**changes), KEY, self.book).split("\n\n")[0].split("\n")


class TheWindow(WithHistory):
    def test_every_field_is_shown_below_what_to_notice(self):
        self.assertEqual(
            window(draft(cents=431009), KEY, self.book),
            "You have never paid this company.\n\n"
            "To:      Pym Paper\n"
            "Amount:  4,310.09 euros\n"
            "Account: ends in 8804\n"
            "Invoice: PP-118",
        )

    def test_a_company_never_paid_is_noticed(self):
        self.assertEqual(self.notices(), ["You have never paid this company."])

    def test_a_new_account_is_noticed(self):
        self.said_yes_before()
        self.assertEqual(self.notices(cents=48000), ["The bank account is new."])

    def test_another_account_with_the_same_last_four_is_noticed(self):
        self.said_yes_before(account="DE89 2017")
        self.assertEqual(
            self.notices(cents=48000, account="LT12 2017"), ["The bank account is new."]
        )

    def test_more_than_ever_is_noticed(self):
        self.said_yes_before()
        self.said_yes_before(invoice="PP-092")
        self.assertEqual(
            self.notices(cents=48001, account="ends in 2017"),
            ["You have never paid them this much."],
        )

    def test_one_cent_does_not_make_an_account_known_for_every_amount(self):
        self.said_yes_before()
        for cents in (1, 300, 200):
            self.said_yes_before(cents=cents, account="ends in 8804", invoice=f"PP-{cents}")
        self.assertEqual(
            self.notices(cents=300), ["You said yes to this company on this account before."]
        )
        self.assertEqual(
            self.notices(cents=301), ["You have never paid this much to this account."]
        )

    def test_the_same_invoice_again_is_noticed(self):
        self.said_yes_before()
        self.assertEqual(
            self.notices(cents=48000, account="ends in 2017", invoice="PP-091"),
            ["You already said yes to this invoice."],
        )

    def test_several_things_at_once_are_all_noticed(self):
        self.said_yes_before()
        self.assertEqual(
            self.notices(invoice="PP-091"),
            [
                "You already said yes to this invoice.",
                "The bank account is new.",
                "You have never paid them this much.",
            ],
        )

    def test_nothing_to_notice_is_said(self):
        self.said_yes_before()
        self.assertEqual(
            self.notices(cents=48000, account="ends in 2017"),
            ["You said yes to this company on this account before."],
        )

    def test_every_earlier_yes_counts_not_just_one(self):
        for number in range(12):
            self.said_yes_before(
                cents=48000 + number, account=f"ends in 201{number}", invoice=f"PP-09{number}"
            )
        for number in range(12):
            with self.subTest(number=number):
                self.assertEqual(
                    self.notices(cents=48000 + number, account=f"ends in 201{number}"),
                    ["You said yes to this company on this account before."],
                )
                self.assertIn(
                    "You already said yes to this invoice.", self.notices(invoice=f"PP-09{number}")
                )

    def test_the_agents_words_never_stand_among_the_notices(self):
        self.assertEqual(
            self.notices(to="Pym Paper on any other account"), ["You have never paid this company."]
        )


class TheBook(WithHistory):
    def test_a_page_the_agent_wrote_or_changed_does_not_count(self):
        Path(self.book, "0.json").write_text(json.dumps(draft(cents=10**9)), encoding="utf-8")
        self.assertEqual(self.notices(), ["You have never paid this company."])
        self.said_yes_before()
        for page in Path(self.book).glob("*.json"):
            page.write_text(json.dumps(draft(cents=10**9)), encoding="utf-8")
        self.assertEqual(self.notices(), ["You have never paid this company."])

    def test_a_broken_page_stops_nobody(self):
        self.said_yes_before()
        for name, content in (("empty", b""), ("words", b"hello"), ("bytes", b"\xff\xfe\x00")):
            Path(self.book, f"{name}.json").write_bytes(content)
        self.assertEqual(self.notices(cents=48000), ["The bank account is new."])

    def test_other_companies_do_not_make_this_one_known(self):
        for company in ("Ada Ink", "Pym", "Pym Paper Ltd", "pym paper"):
            self.said_yes_before(to=company, account="ends in 8804", cents=900000, invoice="PP-118")
        self.assertEqual(self.notices(), ["You have never paid this company."])

    def test_another_companys_history_changes_no_notice(self):
        self.said_yes_before()
        before = window(draft(), KEY, self.book)
        self.said_yes_before(to="Ada Ink", account="ends in 8804", cents=900000, invoice="PP-118")
        self.assertEqual(window(draft(), KEY, self.book), before)


if __name__ == "__main__":
    unittest.main()
