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

24 turns, `qwen3:4b`, 2026-10-15, against the corrected seed data. A turn
counts as correct when it carries no failure of any class and it did the
right *kind* of thing: a tool call where a tool covers the request, prose
where none does.

| Failure mode | Before repair | After repair | Still unresolved after repair |
| --- | --- | --- | --- |
| Malformed arguments | 3 | 4 | 3 |
| Unknown tool name | 0 | 0 | 0 |
| Text where a call was required | 4 | 5 | 3 |
| Chain lost after two or more steps | 1 | 1 | 1 |
| Model call failed (timeout) | 0 | 0 | 0 |

**Before**: 23 tool calls, 18 of 24 turns correct, 0 repairs.
**After**: 26 tool calls, 18 of 24 turns correct, 6 repairs.

| turn | case | before | after |
| --- | --- | --- | --- |
| 03 | clean_prefs | malformed | malformed, **repaired** |
| 08 | relative_date | text_instead_of_call | text, **repaired** |
| 09 | vague | malformed x2 + chain_lost | same, not resolved |
| 13 | absent_category | text_instead_of_call | text + malformed, not resolved |
| 15 | no_id_reference | text_instead_of_call | text x2, not resolved |
| 17 | nonnumeric_id | text_instead_of_call | text, **repaired** |

**Unknown tool name was never observed,** here or in the earlier run. With
five tools, whose names the model reads off the schema list in every
request, it never invented a sixth. The class is instrumented and has no
positive instance; reporting "0 occurrences" is honest only with that
explanation attached.

### 3.1 A tool call delivered as prose

Turn 08 is the sharpest instance of `text_instead_of_call`, and it is not
prose at all:

    USER: Any events in the next two weeks?
    TOOLS: []
    ASSISTANT: {"name": "get_student_preferences", "arguments": {}}

The model chose the right tool and the right arguments, then wrote them into
the content field instead of emitting a tool call. Nothing executed, and the
student would have been shown raw JSON. So the class the assignment names
covers two different failures: answering in words where a call was needed,
and making the call in the wrong channel. The second is the more alarming,
because the decision was correct and only the mechanism failed - no amount
of prompting about when to use a tool addresses it. The repair resolved this
one: reprompted, the model emitted the same call properly.

### 3.2 The comma-joined argument has a cause in the schema, not the model

Turn 09 ("Help me out.") shows the chain that cost the most:

    [1] get_student_preferences({})
    [2] search_jobs({'category': 'full time, part time', ...})   rejected
    [3] search_jobs({'category': 'full time, part time', ...})   identical retry
    [4] search_jobs({'category': 'part time', ...})              accepted

The seed stores a student's preferred categories as one comma-joined string,
"Full Time, Part Time", and `search_jobs` takes `category` as a single enum
value. The model read the preference and passed it through verbatim, which
is the only reading that preserves the student's stated intent. **The data
model and the tool contract disagree, and the model is what absorbs the
disagreement.**

Two things follow. The identical retry at step 3 is a genuine `chain_lost`:
the rejection named the problem and the model repeated the call unchanged.
And the recovery at step 4 is worse than the failure it fixed - the model
dropped "full time" to satisfy the enum, then answered about part-time roles
without telling the student that half of their stated preference had been
discarded. A validator that rejects a list turns a silent wrong answer into
a visible failure, and invites a silently narrowed one.

The honest fix is not in the prompt. Either `category` should accept a list,
or `get_student_preferences` should return the categories already split into
values the tool can take one at a time. That is a change to the contract
between Part A's schema and Part B's tools; it is logged rather than made,
because it surfaced after code freeze.

## 4. The repair path

One reprompt per turn (`MAX_REPAIRS = 1`), triggered by a no-call on a turn
that expects one, or by a tool rejecting its arguments; in the second case
the rejection text is handed back so the model sees what was wrong.

Six repairs fired. Three recovered the turn - 03 (comma-joined cities), 08
(the call written as text) and 17 ("job ABC"). Three did not:

- **09 vague** - repeated the rejected call unchanged, then narrowed it
  (section 3.2).
- **13 absent_category** - "Show me volunteer positions." The model answered
  from the schema's category enum: there is no volunteer category, so no
  such postings. That is defensible, but it asserts a fact about the
  database without querying it. The repair forced a call, the model produced
  `search_jobs({'category': 'volunteer'})` - a value the enum does not
  permit - the validator rejected it, and the model returned its original
  sentence. Net effect: one extra malformed call, nothing resolved. This
  reproduced across both runs of the suite.
- **15 no_id_reference** - "Tell me more about the second one," with no
  antecedent. The repair produced a second no-call, so the turn carries the
  same failure twice.

Correct turns were 18 before and 18 after. The repair path recovers half of
what it touches and adds a failure to about as many, which is why section 6
- where it fabricated data outright - matters more than the totals do.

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
`temperature: 0`, but the runtime is not bit-reproducible, and the two runs
of this suite differ in ways unrelated to the code: turn 09 produced four
tool calls on the corrected seed data and one on the earlier one, turn 10
repeated two correct calls verbatim in the earlier run and not in this one,
turn 22 failed in one pass and was clean in the other with no repair
involved.

So the before/after columns are **not a controlled comparison**, and no
causal claim is made from them. What the two passes support is an inventory:
which failure classes this model produces on realistic input, with a
transcript for each, and what a bounded repair does on the occasions it
fires. The per-turn claims in 3.1, 3.2, 4 and 6 are safe because each rests
on a specific transcript, and turn 13's behaviour reproduced across both
runs.

Raising confidence would mean several samples per turn - 24 turns x 2 passes
x 3 samples is roughly four and a half hours on this machine - which buys
precision on a number that is not the finding. The findings are the two
structural ones in 3.1 and 3.2, the three measurement defects in 5, the
fabrication in 6, and the fact that `unknown_tool` never occurred.
