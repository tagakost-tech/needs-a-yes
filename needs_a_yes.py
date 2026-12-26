"""An agent may draft a payment. Only a person's yes gets it paid.

A yes fits one payment: this company, this amount, this account, this invoice.
It works once. All of this holds while the agent can't reach the key, the bank, the book,
the person's screen and keyboard, or this program.
"""

import hashlib
import hmac
import json
from pathlib import Path
from typing import NamedTuple


class Payment(NamedTuple):
    to: str
    cents: int
    account: str
    invoice: str


class Held(Exception):
    """Nothing was paid. The message says why."""


def pay(payment, yes, key, book, bank):
    """Every line holds the payment unless what it says is true. The last one sends the money.

    yes is what ask() gave back, key a secret the agent never sees,
    book the folder that keeps every yes, bank the function that sends money.
    """
    it_is_easy_to_read(payment)
    there_is_a_yes(yes)
    it_is_for_this_payment(yes, payment, key)
    the_invoice_is_still_open(payment, book)
    bank(payment)


def it_is_easy_to_read(payment):
    """Real text and a short number: an endless one would push the warnings off the screen."""
    if type(payment) is not Payment or [type(value) for value in payment] != [str, int, str, str]:
        raise Held("A payment is a company, an amount in whole cents, an account and an invoice.")
    if not 0 < payment.cents <= 1_000_000_00:
        raise Held("The amount must be from 0.01 to 1,000,000.00 euros.")
    if not all(is_plain(text) for text in (payment.to, payment.account, payment.invoice)):
        raise Held("The company, the account and the invoice must each be one short, plain line.")


def is_plain(text):
    """Nothing hidden, short, and no other alphabet: a Greek Rho looks just like a Latin P."""
    if not text.isascii() or not text.isprintable():
        return False
    return 0 < len(text) <= 60 and text == " ".join(text.split())


def there_is_a_yes(yes):
    """Something was handed in. Whether it is the right yes is for the next line."""
    if not yes:
        raise Held("Nobody said yes.")


def it_is_for_this_payment(yes, payment, key):
    if not hmac.compare_digest(yes.encode(), seal(json.dumps(payment), key).encode()):
        raise Held("The yes was for something else.")


def the_invoice_is_still_open(payment, book):
    """Cross the invoice out in the book first and pay second. One invoice, one payment."""
    # No seal here: the agent can read this name, and a seal it can read counts as a yes.
    invoice = json.dumps([payment.to, payment.invoice])
    try:
        Path(book, f"{hashlib.sha256(invoice.encode()).hexdigest()}.used").touch(exist_ok=False)
    except FileExistsError:
        raise Held("A yes for this invoice was already used.") from None


def seal(text, key):
    """A mark that fits this exact text and no other. Making it takes the key."""
    return hmac.new(key, text.encode(), hashlib.sha256).hexdigest()


def ask(payment, key, book, answer=input):
    """Show the window and wait. Only the word yes counts: not Enter, not OK."""
    said = answer(window(payment, key, book) + "\n\nTo pay this, type yes: ")
    if said.strip().lower() != "yes":
        return None
    text = json.dumps(payment)
    yes = seal(text, key)
    Path(book, f"{yes}.json").write_text(text, encoding="utf-8")
    return yes


def window(payment, key, book):
    """What the person reads. The things to notice come first, then every field."""
    it_is_easy_to_read(payment)
    return "\n".join(
        [
            *notice(payment, earlier(key, book)),
            "",
            f"To:      {payment.to}",
            f"Amount:  {payment.cents // 100:,}.{payment.cents % 100:02} euros",
            f"Account: {payment.account}",
            f"Invoice: {payment.invoice}",
        ]
    )


def earlier(key, book):
    """Every payment this person said yes to. A page without their seal does not count."""
    texts = {
        page.stem: page.read_text(encoding="utf-8", errors="replace")
        for page in Path(book).glob("*.json")
    }
    return [Payment(*json.loads(text)) for name, text in texts.items() if name == seal(text, key)]


def notice(payment, before):
    """How this payment differs from the earlier ones to the same company."""
    same = [old for old in before if old.to == payment.to]
    if not same:
        return ["You have never paid this company."]
    found = []
    if payment.invoice in {old.invoice for old in same}:
        found.append("You already said yes to this invoice.")
    here = [old.cents for old in same if old.account == payment.account]
    if not here:
        found.append("The bank account is new.")
    if payment.cents > max(old.cents for old in same):
        found.append("You have never paid them this much.")
    elif here and payment.cents > max(here):
        found.append("You have never paid this much to this account.")
    return found or ["You said yes to this company on this account before."]
