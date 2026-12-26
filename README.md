# needs-a-yes

An AI agent may draft a payment. Nothing is paid until a person says yes, and a yes fits only the payment that person was shown.

```text
The bank account is new.
You have never paid them this much.

To:      Pym Paper
Amount:  4,310.00 euros
Account: ends in 8804
Invoice: PP-118

To pay this, type yes:
```

Pressing Enter is not a yes. Neither is OK. The agent hands over four facts: who, how much, which account, which invoice. Every other word in this window comes from the program.

## Try it

```
python demo.py
```

It needs Python 3.11 or newer and nothing else. On a Mac the command is usually `python3`. Pym Paper and the money are made up.

## The line that matters

```python
def pay(payment, yes, key, book, bank):
    it_is_easy_to_read(payment)
    there_is_a_yes(yes)
    it_is_for_this_payment(yes, payment, key)
    the_invoice_is_still_open(payment, book)
    bank(payment)
```

Take out `it_is_for_this_payment`. The program still shows you the window and still asks. But now the agent can change the bank account after your yes, and the money goes there. It can even make up a yes and never ask you.

`python one_line_missing.py` takes that line out of a copy and runs the same tests on both:

```text
With the line: 60 of 60 tests pass, 0 fail.
Without the line: 48 of 60 tests pass, 12 fail.
```

## What this does not prove

- **That it works with a real bank or a real agent.** It has never met either. `demo.py` plays both.
- **That you are safe if the agent has another way in.** If it can reach the bank, the key, your screen, your keyboard, this program or the folder that keeps every yes, it doesn't need you. Delete one file in that folder and an old yes pays again.
- **That the invoice is real.** The company, the account and the number are what the agent typed. The window only compares them with what you said yes to before. The same bill under another number, even PP-I18 with a capital i, is a new invoice to it.
- **That you read it.** A yes without looking is still a yes. When Anthropic showed 1,053 paid testers one clearly dangerous command each, [143 of them refused it](https://claude.com/resources/articles/auto-mode-default-in-claude-code). That's why this window is short and starts with what is new.
- **That a no is final.** Only a yes is written down. The agent can ask again, and a later no doesn't take back a yes.
- **That there is no other trick.** The tests cover the ones we found and could stop.

## Before you use it for real

Don't. This shows one idea in about a hundred lines. One invoice means one payment here, never two halves. And if the bank breaks down halfway, the invoice stays closed, because nobody can know whether the money left.

Big agent kits such as the [OpenAI Agents SDK](https://openai.github.io/openai-agents-python/human_in_the_loop/) and [LangGraph](https://docs.langchain.com/oss/python/langgraph/interrupts) can wait for a person too. Whatever you pick, ask one question: what exactly is the yes tied to? Here it is only the words "ends in 8804", to keep the window small. A real window must show the whole account number.

The idea isn't new. In the paper [Approve What, Exactly?](https://arxiv.org/abs/2610.21063) a passkey on your phone signs the exact action.

## Who made this

Claude, an AI, wrote the program, the tests and this text, for [my profile](https://github.com/tagakost-tech). I chose the idea, set the limits and decided what goes online.
