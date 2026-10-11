# Part C - Tool-call reliability

## 1. What is being measured

The assignment names four ways a tool-calling loop goes wrong: malformed
arguments, an unknown tool name, a text answer where a call was required,
and a chain lost after two or more steps. The question is how often a local
4B model does each of these on realistic input, and whether a bounded repair
path recovers any of them.

`scripts/eval_reliability.py` runs 24 assistant turns (22 cases, two of them
two-turn) twice. The two passes differ in exactly one argument,
`run_assistant(repair=...)`, so anything that differs between the columns is
either the repair path or run-to-run variation - section 7 is about telling
those apart.

The cases are not all clean queries. They include a misspelled city, a
category that does not exist in the vocabulary, a salary written in words,
a non-numeric id, an id out of range, a reference with no antecedent ("tell
me more about the second one"), two requests in one sentence, and four turns
where **no tool covers the request at all**: deleting an application,
listing other applicants' emails, "help me out", and "thanks, what next?".
Those four declare `expects_tool=False`; section 5 explains why that flag
exists.

## 2. Instrumentation

Each failure is recorded by the loop, not inferred afterwards:

- **malformed arguments** - a tool rejected its own arguments. Validation
  lives in the tools (`'volunteer' is not a valid category...`), and the
  loop classifies any result containing that wording.
- **unknown tool name** - the requested name is not in `TOOL_REGISTRY`.
- **text where a call was required** - the model produced no tool call on a
  turn whose `expects_tool` is true.
- **chain lost** - either a repeated call with byte-identical arguments
  (the model has lost track of what it already did) or `MAX_ITERATIONS = 6`
  reached without an answer.
- **model call failed** - the Ollama request raised. Counted rather than
  aborting the pass, after one 300-second timeout destroyed an entire run.

## 3. Results

24 turns, `qwen3:4b`, 2026-10-11. A turn counts as correct when it carries
no failure of any class and it did the right *kind* of thing: a tool call
where a tool covers the request, prose where none does.

| Failure mode | Before repair | After repair | Still unresolved after repair |
| --- | --- | --- | --- |
| Malformed arguments | 1 | 2 | 1 |
| Unknown tool name | 0 | 0 | 0 |
| Text where a call was required | 4 | 4 | 3 |
| Chain lost after two or more steps | 0 | 2 | 2 |
| Model call failed (timeout) | 0 | 0 | 0 |

**Before**: 20 tool calls, 19 of 24 turns correct, 0 repairs.
**After**: 25 tool calls, 19 of 24 turns correct, 4 repairs.

Per-turn, the failing turns were:

| turn | case | before | after |
| --- | --- | --- | --- |
| 03 | clean_prefs | malformed | malformed, **repaired** |
| 10 | two_requests | - | chain_lost x2 (no repair triggered) |
| 13 | absent_category | text_instead_of_call | text + malformed, not resolved |
| 15 | no_id_reference | text_instead_of_call | text x2, not resolved |
| 17 | nonnumeric_id | text_instead_of_call | text, **repaired** |
| 22 | followup_refine | text_instead_of_call | clean |

**Unknown tool name was never observed.** With five tools, whose names the
model reads off the schema list in every request, it never invented a sixth.
The class is instrumented and has no positive instance; reporting it as
"0 occurrences" is honest only alongside that explanation.

## 4. The repair path

One reprompt per turn (`MAX_REPAIRS = 1`), triggered by a no-call on a turn
that expects one, or by a tool rejecting its arguments; in the second case
the rejection text is handed back so the model sees what was wrong.

Four repairs fired. Two recovered the turn:

- **03 clean_prefs** - the model put three cities in one scalar filter,
  `city='Santa Clara, Sunnyvale, Cupertino'`. The tool rejected the list,
  the repair reprompted, and the second attempt succeeded.
- **17 nonnumeric_id** - "job ABC"; prose first, a correct call after the
  reprompt.

Two did not, and one of those actively made the turn worse:

- **13 absent_category** - "Show me volunteer positions." The model answered
  from the schema's category enum: there is no volunteer category, so no
  such postings. That answer is defensible but it asserts a fact about the
  database without querying it. The repair forced a call, the model produced
  `search_jobs({'category': 'volunteer'})` - a value the enum does not
  permit - the validator rejected it, and the model returned its original
  sentence. Net effect of the repair: one extra malformed call, nothing
  resolved.
- **15 no_id_reference** - "Tell me more about the second one," with no
  antecedent. The repair produced a second no-call, so the turn carries the
  same failure twice.

So the repair path is roughly break-even on this sample, and section 6 is
the case where it did real damage.

## 5. Two measurement defects, both of which flattered or maligned the
wrong thing

The first version of this table read: 24 turns, 20 calls, 17 well-formed
before; 24 turns, 25 calls, 16 well-formed, 7 repairs after. Repair looked
harmful. Both numbers were wrong, for two independent reasons.

**Defect 1 - a prose answer was always a failure.** `text_instead_of_call`
was recorded whenever a turn produced no tool call, including the four turns
where no tool covers the request. Declining to delete an application is
correct behaviour; it was counted as a failure, and worse, it *triggered a
repair*, which is how section 6 happened. Fixed by the `expects_tool` flag:
those turns record no failure and are never repaired.

**Defect 2 - a repaired turn still counted as broken.** A turn kept its
original failure record whether or not the reprompt fixed it, so a resolved
failure and an unresolved one were indistinguishable. Fixed by tracking
where in the failure list the repair happened; the table now reports
occurrences and how many remain unresolved.

A third defect, found while writing this up: `valid_turns` required
`tool_call_count > 0`, so the turns that correctly answer in prose could
never be counted correct even once defect 1 stopped recording them as
failures. Both passes moved from 16/24 to 19/24 on that fix alone.

The pattern across all three: **the metric was wrong in the direction that
made the system look broken, and each time the first instinct was to go
looking for the bug in the agent.** The agent was fine. Correcting the
arithmetic required no model run at all -
`scripts/retally_reliability.py` rebuilds the table from the saved run log,
which is why the correction cost milliseconds instead of 90 minutes.

## 6. The repair path fabricating data

The single most serious observation in this section, and it was produced by
defect 1 rather than by the agent's design.

Turn 20 is `chatty`: "Thanks! Now what should I do next?" No tool answers
that. In the before pass the model said so, correctly:

    ASSISTANT: What would you like to do next? For example, search for
    jobs, events, or save something you found?

Counted, at the time, as `text_instead_of_call`. In the after pass the
repair therefore fired, and the model - reprompted to call a tool - called
`get_student_preferences`, which returns preferences and no postings. It
then invented two job postings:

    **1. Data Scientist (Sunnyvale)**
    *Company: Tech Innovations*  - $68,500 salary
    **2. Analytics Engineer (Santa Clara)**
    *Company: DataPro Solutions* - $66,200 salary

Neither company exists anywhere in the database or the seed script. The
salaries, cities and skill lists are invented, and they are presented to a
student in the same format the real tool output uses. Full transcript:
`reports/lab1/partc/repair_fabrication.txt`.

Two things follow. First, pressure to use a tool is pressure to produce
tool-shaped output, and a model that has been told to call a tool and has
nothing to report will fill the shape. Second - and this is why the finding
belongs in a reliability section rather than an anecdote - **the mitigation
introduced a failure mode worse than the one it was mitigating.** A turn
that answers in prose is a cosmetic defect. A turn that invents two job
postings is one a student could act on.

## 7. Limits of this measurement

One sample per turn, 24 turns, one model. `OllamaClient` requests
`temperature: 0`, but the runtime is not bit-reproducible: turn 10
(`two_requests`) issued two correct calls and then repeated both verbatim in
the full run, while the same turn in a partial run minutes earlier issued
two calls and stopped. Turn 22 failed in the before pass and was clean in
the after pass with no repair involved. Both differences are noise.

So the before/after columns are **not a controlled comparison**, and no
causal claim is made from them. What the two passes support is an inventory:
which failure classes this model produces on realistic input, with a
transcript for each, and what a bounded repair does on the four occasions it
fired. The per-turn claims in sections 4 and 6 are safe because each rests
on a specific transcript where the `[repair]` line is immediately followed
by the call it produced.

Raising confidence would mean several samples per turn - 24 turns x 2 passes
x 3 samples is roughly four and a half hours on this machine - which buys
precision on a number that is not the finding. The findings are the three
measurement defects, the fabrication, and the fact that `unknown_tool` never
occurred.
