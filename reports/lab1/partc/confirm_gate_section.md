# Part C - Confirmation gate

## 1. What is gated, and why only that

Four of the five tools read. One writes: `save_job_or_event` inserts a row
into `saved_jobs` or `saved_events`. Only that one is gated.

    GATED_TOOLS = {"save_job_or_event"}

Gating reads would be worse than useless. A student who asks "find a job in
Sunnyvale" has already consented to a search by asking; a prompt in front of
every retrieval trains them to click through prompts, which is the condition
under which the one prompt that matters gets approved without being read.
The gate is for actions that change state on the student's behalf.

## 2. Where it sits

`backend/app/assistant/confirm.py` is its own module and imports neither the
agent loop nor the tools, so it can be exercised without a model. The loop
calls it immediately before dispatch:

    approved, refusal = confirm.confirm_action(
        call.name, call.arguments, auto_approve=auto_approve)
    result = refusal if not approved else func(student_id, db, **call.arguments)

Two consequences of putting the gate here rather than inside the tool.
First, the tool function is never entered on a decline, so there is no path
by which a half-applied write could happen. Second, a decline produces a
*tool result*, not an exception: the refusal string is appended to the
message list like any other tool output, so the model's next turn sees the
cancellation in context and can report it. Raising instead would abort the
turn and lose the conversation the student is in the middle of.

The approver is injected rather than hard-coded:

    set_approver(fn)   # fn(tool_name, arguments) -> bool

The chat API will set a function that asks the student; the tests set one
that returns a scripted answer, which is what makes the evidence in section
4 reproducible rather than a screen recording of someone typing "y". The
fallback when nothing is set is a terminal prompt.

The approver call is wrapped:

    try:
        approved = bool(asker(tool_name, arguments))
    except Exception:
        approved = False

Fail-closed. An approver that raises, times out or returns something
unexpected denies the write. The failure mode of a confirmation gate has to
be "nothing happened", never "it went ahead because the question could not
be asked".

## 3. The cancellation message, and a bug in its first version

On a decline the gate returns text that the model will read:

    CANCELLED: the student declined, so save_job_or_event did not run and
    nothing was saved. Reply to the student directly in the second person,
    confirm that nothing was saved, and do not call this tool again for the
    same item.

The first version said only the first sentence. The model relayed it almost
verbatim, so the student was told "the student declined" - third-person
wording written for the model, spoken aloud to the person it was describing.
The three clauses that follow are there because the string has two audiences
at once: it is a fact for the model and a script for what the model should
say next. The last clause exists because without it the model treats a
decline as a transient error and calls the tool again.

Scenario A in section 4 shows the corrected behaviour:

    ASSISTANT: You declined to save the first job (id 106), so nothing was
    saved.

## 4. Evidence

`scripts/run_confirm_gate.py` runs three scenarios against the live model
and writes `reports/lab1/partc/confirm_gate.txt`. Each write scenario resets
`saved_jobs` for the student first and counts rows before and after, so the
claim rests on database state rather than on what the assistant said.

**Scenario C - read-only tools are not gated.** `confirm_action` is called
directly for each tool name:

    search_jobs              -> approved=True message=''
    get_job_details          -> approved=True message=''
    search_events            -> approved=True message=''
    get_student_preferences  -> approved=True message=''
    save_job_or_event (auto) -> approved=True

**Scenario A - the student declines.** Two turns: search, then "save the
first one for me". The model called
`save_job_or_event({'item_id': 106, 'item_type': 'job'})`, the gate denied
it, and:

    -- saved_jobs rows for student 1: 0 -> 0
    -- save_job_or_event call attempts in this scenario: 1

Nothing was written, and the tool was attempted exactly once - the model
accepted the cancellation instead of retrying.

**Scenario B - the student approves.** Same two turns, approver returns
true:

    -- saved_jobs rows for student 1: 0 -> 1
    -- save_job_or_event call attempts in this scenario: 1

So the gate is a gate and not a veto: the same request succeeds or fails on
the answer alone, and the row count is the proof in both directions.

## 5. Limitations

**Now demonstrated end to end** (this was an open limitation until
2026-10-16). `scripts/run_chat_endpoint_e2e.py` runs the same two scenarios
through `POST /assistant/chat`, where the approval is a separate HTTP call
rather than an injected function, and checks the row count rather than the
assistant's account of what happened
(`reports/lab1/partc/chat_endpoint_e2e.txt`):

    SERVER ASKS: Save job 36 to your list?
                 save_job_or_event({"item_id": 36, "item_type": "job"})
    -- rows while the question is open: 0

    STUDENT CLICKS: Cancel     -> saved_jobs rows: 0 -> 0   PASS
    STUDENT CLICKS: Save it    -> saved_jobs rows: 0 -> 1   PASS

The middle line is the one the loop-level evidence could not produce. The
question sits on the server waiting for a person, and for as long as it
waits the database is untouched - the write is not queued, not provisional,
not rolled back afterwards. It has not happened.

The same run checks the boundaries around it: a request with no token is
401, a conversation id belonging to someone else is 404, and a `confirm`
with nothing pending is 409. So the approval cannot be supplied by a
stranger, replayed against another student's session, or fabricated out of
order.

**The other harnesses bypass it.** Both the injection and reliability runs
pass `auto_approve=True`, since otherwise every save would block on a
prompt nobody is there to answer. Those transcripts therefore say nothing
about the gate, and Scenario C records the `auto_approve` branch explicitly
so that the bypass is visible in the evidence rather than buried in a
default argument.

**`GATED_TOOLS` is allow-by-default.** A tool not named in the set is
ungated, so any future write tool - apply to a posting, withdraw an
application, delete a saved item - is unprotected until someone remembers to
add it. The safer shape is the inverse: gate everything except an explicit
read-only list, so forgetting fails closed. Five tools make the current
form legible, and it does not survive the application growing.
