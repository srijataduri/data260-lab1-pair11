# Tool-call reliability

Recomputed from reliability_run.log by `scripts/retally_reliability.py`. Both passes run the same 24 assistant turns; the only difference is `run_assistant(repair=...)`.

A turn counts as correct when it carries no failure of any class and it did the right *kind* of thing: it called a tool where a tool covers the request, or answered in prose where none does (four of the 24 turns are of that second kind).

| Failure mode | Before repair | After repair | Still unresolved after repair | Example |
| --- | --- | --- | --- | --- |
| Malformed arguments | 1 | 2 | 1 | [clean_prefs] get_student_preferences({}); search_jobs({'title': 'Data Science, Analytics', 'city': 'Santa Clara, Sunnyvale, Cupertino', 'skills': 'Python |
| Unknown tool name | 0 | 0 | 0 |  |
| Text where a call was required | 4 | 4 | 3 | [absent_category] There are no volunteer positions available in the system. The system only supports job categories: full time, part time, on campus, and inte |
| Chain lost after two or more steps | 0 | 2 | 2 | [two_requests] repeated an identical call: search_events({'date_from': '2026-11-01', 'date_to': '2026-11-30'}) |
| Model call failed (timeout) | 0 | 0 | 0 |  |

**Before repair**: 24 turns, 20 tool calls, 19 turns correct, 0 repair attempts.

**After repair**: 24 turns, 25 tool calls, 19 turns correct, 4 repair attempts.
