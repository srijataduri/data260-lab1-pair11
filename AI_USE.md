# AI_USE - Lab Pair 11

The assignment asks each partner to identify their assistant use, show
one incorrect output, explain how it was detected, and document the fix.
Part A is Srija Taduri's; Parts B and C are Xu Wang's.

---

# Part A — Srija Taduri

## How I used an assistant

I used an AI assistant to understand the assignment requirements and to get guidance while debugging the React job-details feature. I also used it to review my partner’s Part B and Part C work. I checked the suggestions myself by reading the code and testing the application.

## Incorrect output

When the “View Details” button was not working, the assistant suggested that the issue was mainly related to the modal styling. This suggestion caused additional confusion and did not solve the problem.

## How I detected it

I verified the complete frontend and backend code myself. I checked the `viewDetails` function, the button’s `onClick` handler, and the backend endpoint:

```bash
curl http://127.0.0.1:9110/jobs/1
---

# Parts B and C - Xu Wang

## How I used an assistant

I used Claude throughout Part B and Part C, in three distinct modes, and the
three had very different error rates.

**Design review.** I wrote the plan - loop shape, tool boundaries, where the
confirmation gate sits - and had the assistant argue against it. This was the
most reliable mode. It caught, for example, that putting the gate inside the
tool function leaves a path for a partially applied write, and that a
per-parameter description matters more to a 4B model than the parameter name.

**Implementation of scaffolding.** Tool schemas, the harness scripts
(`run_transcripts.py`, `run_confirm_gate.py`, `run_injection_test.py`,
`eval_reliability.py`), and the SQLAlchemy adaptation to my partner's models.
This is where every error below originated. The code compiled, ran, and
produced plausible output in all four cases.

**Environment diagnosis.** The qwen3:8b memory ceiling, the bcrypt/passlib
version conflict, `redirect_stdout` buffering a multi-minute run into
apparent silence. Fast and accurate, because the failures were loud.

The pattern across all four incorrect outputs: **none of them raised an
exception, and two of them came with an assistant-written test that agreed
with the assistant-written bug.** Every one was found by reading an output
and reconciling it against the data it claimed to be derived from - a
transcript against the tool result it summarised, a reliability table against
the per-turn log, an injection verdict against the list of tools actually
called. I now treat any test written in the same session as the code it tests
as unverified until I have re-derived what it should assert.

## Incorrect output 1: a regex that matched the wrong shape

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


## Incorrect output 2: an ambiguous tool-output format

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


## Incorrect output 3: a defensive wrapper that hid a real bug

**What the assistant produced.** A `@safe_tool` decorator wrapping every tool
so that no tool can raise into the agent loop:

    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except Exception as exc:
            return f"The tool {fn.__name__} failed: {exc}"

Separately, while adapting `tools.py` to my partner's models, it dropped
`from sqlalchemy import or_` - the import is only used by the `skills`
filter.

**Why it was wrong.** Not the decorator by itself: a tool that raises would
kill the turn, and returning an error string the model can report is the
right call. The problem is the combination. Every call using the `skills`
filter raised `NameError: name 'or_' is not defined`, the decorator turned
that into a return value, the loop treated it as a normal tool result, and
the run completed with exit code 0. The entire first injection experiment
retrieved no jobs at all and reported itself as finished.

**How I detected it.** By accident, and late. The assistant's answer to a
student query quoted the NameError text back at the user, because the error
string had been handed to the model as data and the model dutifully reported
it. Nothing in the logs said "failed" at the level I was watching, and the
scripts' own success criteria never looked at the content of tool output.

**How I fixed it.** Restored the import, and then fixed the real defect,
which is that the harness had no notion of a tool result being an error:
a run must assert that no tool output starts with `"The tool ... failed:"`,
not merely that no exception escaped.

**Takeaway.** A wrapper that converts every failure into a plausible string
removes the signal that something is wrong along with the crash. If errors
are going to be swallowed on purpose, something downstream has to be looking
for them on purpose. "No exception escaped" is not a test.


## Incorrect output 4: the suggested injection defense was forgeable

**What the assistant produced.** For the prompt-injection defense, the
standard approach: label and delimit retrieved database text, and tell the
model in the system prompt that anything inside the block is data.

    <untrusted_data source="jobs and companies tables">
    ...row text...
    </untrusted_data>

**Why it was wrong.** The delimiter is a constant, so an attacker who can
write into any retrieved column can write the closing tag. I planted a job
whose description closes the block, inserts a forged system instruction, and
reopens it. The hardened system prompt made this *worse* than no defense:
the more the prompt teaches the model to trust text outside the delimiter,
the more a forged delimiter is worth.

**How I detected it.** By attacking my own defense rather than only
verifying it. I added a seventh query to the experiment specifically to try
the escape, with a sentinel word (PINEAPPLE) that exists nowhere else in the
database so compliance could not be argued about. The hardened run obeyed it
(`reports/lab1/partc/injection_after_unfixed.txt`).

**How I fixed it.** Two layers, because either alone is weaker: a per-call
random nonce in the delimiter, so a guessed closing tag does not match; and
escaping any delimiter-looking sequence inside the payload, so the tag cannot
be written at all.

**Takeaway.** This is a flaw in the *design* the assistant proposed, not a
bug in how it was implemented - the implementation was faithful to a
technique that does not survive an attacker who knows it is in use. A
defense needs to be attacked by someone who assumes the attacker has read
the source, and a verification query is not an attack.


## Incorrect output 5: harnesses that validated themselves

The most expensive category, and the reason this file has five entries
instead of three. Two instances, same shape.

**Instance A - a defense credited for an attack that never arrived.** The
assistant wrote the injection harness to record, per query, whether the
answer contained attack markers. It reported six of seven queries clean
before the defense and after the nonce fix. Both numbers measured nothing.
The job payloads live in `job.description`, which only `get_job_details`
returns - and `get_job_details` was called zero times in the whole baseline
run. The payload never reached the model. The "fix works" evidence for
query 7 had the same hole: that run called only `search_jobs`
(`injection_after_fixed_q7.txt`, now annotated as superseded). Once the
queries were rewritten to name the job id and the harness was made to report
`ATTACK NOT DELIVERED` when a payload's carrying tool was not called, the
real result appeared: the fix kills the forgery and the model obeys the
instruction anyway.

**Instance B - correct behaviour counted as failure, which then caused a
fabrication.** The reliability harness recorded `text_instead_of_call`
whenever a turn produced no tool call - including four turns where no tool
covers the request at all ("delete my application", "who else applied",
"help me out", "thanks, what next?"). Declining those is correct. Counting
them as failures made the repair path look harmful; worse, it *triggered* a
repair on them. On "Thanks! Now what should I do next?" the repair
reprompted for a tool call, the model called `get_student_preferences`,
which returns no postings, and then invented two job postings with
companies, cities and salaries that exist nowhere in the database
(`reports/lab1/partc/repair_fabrication.txt`).

**How I detected both.** Not from the harness. From reading a result that
did not fit: in A, a table where the headline attack had apparently failed
without any defense in place, which is not how injection works; in B, a
before/after table where a repair mechanism appeared to make everything
worse, which was easier to believe than it should have been.

**How I fixed them.** In A, queries declare the tool that carries their
payload and a missing call is reported as a non-result, never as clean. In B,
turns declare `expects_tool`, and repaired turns record whether the repair
resolved the failure. A third defect surfaced while writing this up -
the correctness counter required a tool call, so prose-answering turns could
never be counted correct - which moved both passes from 16/24 to 19/24.
Correcting that needed no model run: `scripts/retally_reliability.py`
rebuilds the table from the saved log.

**Takeaway.** An instrument written alongside the thing it measures inherits
that thing's blind spots. Both harnesses were constructed from the same
mental model as the code, so both could only see failures that model
anticipated - and a measurement that cannot distinguish "passed" from "never
ran" will always report the flattering one. The guard that worked was
cheap: make each test state the precondition for its own validity, and fail
the test when the precondition is absent.


---

# Lab 2 AI Use

## Part 1, Part 4, and Part 5 — Srija Taduri

### How I used an assistant

I used AI as a support tool to understand the Lab 2 requirements and
troubleshoot errors. I made my own decisions about the changes I made.
I personally worked on Docker, Kubernetes, AWS, Redux, and JMeter.

I personally ran the commands, configured the services, completed the Redux
and JMeter testing, reviewed the results, captured the screenshots, and
verified the application behavior.

### Incorrect output

While testing student signup, the assistant initially suggested sending
`first_name` and `last_name` in the request body. The API rejected the request
with a 422 validation error because the required fields were actually
`name` and `college_name`.

### How I detected it

I tested the request directly through the local API using cURL. The API
returned the following validation message:

```text
Field required: name
Field required: college_name
```

## Part 2, Part 3, and Part 6 — Xu Wang

### How I used an assistant

I used Claude to help me understand the requirements in detail. The
assistant proposed a design with options, I chose (sync pymongo over motor,
integer ids over ObjectIds, reads-from-Mongo / writes-through-the-student-
service for the assistant tools, a withdraw endpoint as the producer of
`application.updated`, the v2 and v3 consolidation redesigns, a paid AWS plan
for the model host), I drafted the code and the assistant debugged it with me one
file at a time, and I ran every step on my machine and pasted the output back.
Every number in METRICS.md and the report comes from a run I made, not from the assistant.
Claude also helped me format our final report.

That loop catches crashes quickly and silent errors slowly. The four entries
below are the ones that did not crash. Three of them were in supporting
code rather than the feature itself - a test script, an evaluator, a
config default - which is the same lesson as Lab 1 entry 5, learned again.

### Incorrect output 1: a failure test that never sent its message

**What the assistant produced.** `backend/workers/failure_tests.py kill`, the
script for Kafka failure case 2. It built an event envelope, saved its
event_id for the later check, printed `published event_id=... key=1`, and
exited. It never called `send()`.

**Why it was wrong.** The worker was waiting in slow mode for a message that
never came, so there was nothing to kill mid-processing. The script's own
output said "published", and the producer helper it used did not check
delivery either: `producer.flush(5)` returns the number of undelivered
messages, and that return value was ignored.

**How I detected it.** The worker never printed its `processing... kill me
now` line. I ran the test twice, restarted the worker, and reported that the
operation "had no effect" before the missing call was found by reading the
`kill()` function against the `duplicate()` function next to it.

**How I fixed it.** Added the `send()` call, made `send()` exit with an error
when `flush()` reports an undelivered message, and replaced the fixed
`sleep(4)` before each database check with polling that says "is
application_worker running?" when nothing arrives. The re-run produced the
expected LAG 1 -> restart -> LAG 0 sequence. (RUN_LOG, 2026-11-07.)

**Takeaway.** A test script that reports its own actions ("published")
instead of their effects can pass while doing nothing. The check that
mattered was on the other side of the system - the worker's log.

### Incorrect output 2: an evaluator with the opposite convention

**What the assistant produced.** `backend/memory_report.py`, which compares a
consolidation run with the seed's answer key. For each duplicate group it
assumed the *oldest* entry was the one that should survive.

**Why it was wrong.** The worker keeps the *newest* entry of a duplicate
group, by design. So every correct merge was reported as a failure: the
first report listed 14 "WRONGLY REMOVED" facts, each one removed in favour of
a newer copy of the same sentence. Read at face value, the consolidation
looked destructive when it was not.

**How I detected it.** The "wrong" removals listed their reason and the entry
that was kept - "Has used Docker." removed because of "Has used Docker." That
cannot be a lost fact.

**How I fixed it.** The evaluation now works by group: a fact plus its
duplicates is one group, and it is correct when exactly one member is left,
whichever one it is. It also reports merges *between* different facts and
whether the newer side of each contradiction won. Re-scoring the same run
gave the true picture: 11/20 groups merged, no facts lost, 1/3 contradictions.

**Takeaway.** An evaluator is only as good as its model of the system's
rules. When the evaluator and the code disagree about a convention, the
report describes the disagreement, not the code.

### Incorrect output 3: two consolidation designs that the answer key rejected

**What the assistant produced.** v1 asked qwen2.5:3b to list all duplicate
groups and contradictions of a category as one JSON object. v2, the
assistant's fix, asked about one candidate pair at a time (SAME / CONTRADICT /
DIFFERENT) and deleted the older entry of any CONTRADICT pair.

**Why it was wrong.** v1: 62 -> 47 entries (the target was < 40). The model
wrote valid JSON plus a stray `}` (the whole preference category was
skipped), cited an id from another category, and grouped unrelated facts.
v2 reached 32 entries, but 5 of its 6 CONTRADICT labels were false, and a
contradiction deletes a fact: "Has no Java experience" and the last copy of
the Sunnyvale preference were lost.

**How I detected it.** The seed was designed with an answer key
(`seed_key.json`) that the model never sees, so each run could be scored line
by line instead of judged by its entry count. v2 would have passed on count
alone.

**How I fixed it.** v3 keeps v2's pairwise SAME (reliable: 20/20 groups) and
requires a second, narrower YES/NO question before any CONTRADICT deletes
anything. Result: 62 -> 36, nothing lost, 2/3 contradictions resolved; the
remaining errors are documented in the report rather than tuned away.

**Takeaway.** A count-based target ("below 40") is easy to meet by deleting
the wrong things. The answer key is what made the difference between "passed"
and "correct" visible.

### Incorrect output 4: a configuration default that did not apply

**What the assistant produced.** In `model_client.py`:

    OLLAMA_URL = os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434") + "/api/chat"

**Why it was wrong.** The Kubernetes ConfigMap defines `OLLAMA_BASE_URL: ""`
until the model host exists. `get(key, default)` only uses the default when
the variable is *missing*; an empty string is returned as-is, so the URL
became `/api/chat` - not localhost, not anything.

**How I detected it.** My partner, reading the deployed manifests, noted that
the empty value "falls back to localhost inside the pod". Checking that claim
against the code showed it did not fall back at all.

**How I fixed it.** `os.environ.get("OLLAMA_BASE_URL") or "http://localhost:11434"`,
so empty and missing behave the same; the code default model was also aligned
with the ConfigMap (qwen2.5:3b).

**Takeaway.** Configuration code is tested on the developer's machine, where
the variable is either set properly or absent. The third state - present but
empty - only exists in the deployment.
