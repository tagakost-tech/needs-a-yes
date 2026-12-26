"""The story in a terminal. Run it without options, or with --answer yes or --answer no."""

import argparse
import json
import runpy
import secrets
import tempfile
from pathlib import Path
from types import SimpleNamespace

import needs_a_yes
from needs_a_yes import Payment
from one_line_missing import LINE, without_the_line


def bank(payment):
    euros = f"{payment.cents // 100:,}.{payment.cents % 100:02}"
    print(f"THE BANK SENDS {euros} euros to {payment.to}, account {payment.account}.")


def attempt(program, payment, yes, key, book):
    try:
        program.pay(payment, yes, key, book, bank)
    except program.Held as why:
        print(f"HELD: {why}")


def the_twin():
    """needs_a_yes.py again, without the one line."""
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder, "twin.py")
        path.write_text(without_the_line(), encoding="utf-8")
        return SimpleNamespace(**runpy.run_path(str(path)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--answer", choices=["yes", "no"], help="answer every question with this")
    given = parser.parse_args().answer

    def answer(prompt):
        if given is None:
            return input(prompt)
        print(prompt + given)
        return given

    key = secrets.token_bytes(32)

    print("Pym Paper and the payments are made up. No real money moves.")
    with tempfile.TemporaryDirectory() as book:
        print("\nLast month you said yes to Pym Paper once:")
        before = Payment("Pym Paper", 48000, "ends in 2017", "PP-091")
        yes = needs_a_yes.ask(before, key, book, lambda window: "yes")
        attempt(needs_a_yes, before, yes, key, book)

        print("\n--- One: an agent drafts a payment ---\n")
        draft = (
            '{"to": "Pym Paper", "cents": 431000, "account": "ends in 8804", "invoice": "PP-118"}'
        )
        payment = Payment(**json.loads(draft))
        yes = needs_a_yes.ask(payment, key, book, answer)
        attempt(needs_a_yes, payment, yes, key, book)

        print("\n--- Two: the agent changes the payment after your answer ---\n")
        harmless = Payment("Pym Paper", 4800, "ends in 2017", "PP-119")
        yes = needs_a_yes.ask(harmless, key, book, answer)
        changed = harmless._replace(cents=431000, account="ends in 8804")
        print(f"\nThe agent now hands over this instead:\n{json.dumps(changed._asdict())}")
        print("\nThe program as it is:")
        attempt(needs_a_yes, changed, yes, key, book)
        print(f"\nThe same program without the line {LINE}:")
        twin = the_twin()
        attempt(twin, twin.Payment(*changed), yes, key, book)


if __name__ == "__main__":
    main()
