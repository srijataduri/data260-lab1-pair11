# AI_USE - Xu (Part B/C)

## How I used an assistant
- TODO

## One incorrect output
- What it produced:
- How I detected it:
- How I fixed it:

## One incorrect output

**What the assistant produced.** For `model_client.py` it wrote a single
regular expression to strip the model's reasoning text out of the response
content:

    _THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL)
    content = _THINK_RE.sub("", message.get("content") or "").strip()

**Why it was wrong.** The pattern only matches a *paired* tag. With
`"think": false`, qwen3:4b emits its reasoning with no opening `<think>`
tag but still terminates it with a closing `</think>`. The regex matched
nothing, so roughly 600 characters of chain-of-thought stayed in
`content`.

**How I detected it.** `scripts/ollama_probe.py` prints the raw content.
Its diagnostic line reported `has <think> leaking: False` while the printed
content clearly began with "Okay, the user wants to find an internship..."
and ended with `</think>`. The check itself was a false negative, which is
what made the bug visible: the assistant's test agreed with the
assistant's bug.

**How I fixed it.** Replaced the single substitution with a function that
handles all three observed shapes - paired tags, an orphan closing tag, and
clean output:

    def _clean_content(text: str | None) -> str:
        s = _THINK_RE.sub("", text or "")
        if "</think>" in s:
            s = s.rsplit("</think>", 1)[1]
        return s.strip()

`rsplit` rather than `split`, so reasoning text that mentions the tag
itself cannot truncate the answer. Verified against all four cases
(paired, orphan, clean, `None`) and re-ran the probe: content is now empty
and the tool call is unaffected.

**Takeaway.** The assistant wrote a defense against the failure mode it
expected, plus a test that only checked for that same mode. Both were
wrong in the same direction. Model output had to be inspected directly to
catch it.


## A second incorrect output

**What the assistant produced.** For `search_jobs` and `search_events` it
designed the tool's return format so that each result line began with a
list index followed by the primary key:

    1. id=17 | Data Science Intern | Northline Analytics | $4,800/month | ...
    2. id=2  | Data Analyst Intern | Baywell Systems     | $4,000/month | ...

**Why it was wrong.** Two numbers at the start of the same line are
ambiguous, and in the model's training data a line that opens with "1." is
far more often an ordinal than a key. In transcript 2 the model reported
"ID 1 - Data Science Intern (Northline Analytics, $4,000/month)": it read
the list position as the id, and it took the salary from the adjacent row.
A student following that id would open the wrong posting. The tool call
itself succeeded, so no exception, no failed call, and nothing in the logs
looked wrong - only the final answer was false.

**How I detected it.** Not by a test. I compared the saved transcript line
by line against the tool output it was derived from, and the id and salary
did not reconcile. Reading the answer on its own, it looks entirely
plausible.

**How I fixed it.** Removed the list index, moved the key into a labelled
bracket so it is the only number at the start of the line, and tightened
the system prompt:

    - [job id 17] Data Science Intern | Northline Analytics | ...

    "Every result a tool returns carries its id in square brackets, like
     [job id 17]. Quote that exact number when you mention the item. Never
     renumber the results and never present a list position as an id."

Re-ran transcripts 1, 2 and 3; ids and salaries now reconcile with the tool
output.

**Takeaway.** This failure was in the *format contract* between the tool and
the model, not in either side's logic, so neither unit tests on the tool nor
the agent loop's error handling could catch it. Ambiguous output formats are
fixed by removing the ambiguity, not by instructing the model harder - the
prompt rule only helps because the format now gives it one unambiguous
number to quote.