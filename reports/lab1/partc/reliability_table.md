# Tool-call reliability

Generated 2026-10-15 13:42, model qwen3:4b. Both passes run the same 24 assistant turns; the only difference is `run_assistant(repair=...)`.

| Failure mode | Before repair | After repair | Still unresolved after repair | Example |
| --- | --- | --- | --- | --- |
| Malformed arguments | 3 | 4 | 3 | [clean_prefs] search_jobs({'city': 'Santa Clara', 'skills': 'Python, SQL', 'min_salary': 65000, 'category': 'f |
| Unknown tool name | 0 | 0 | 0 |  |
| Text where a call was required | 4 | 5 | 3 | [relative_date] {"name": "get_student_preferences", "arguments": {}} |
| Chain lost after two or more steps | 1 | 1 | 1 | [vague] repeated search_jobs with identical arguments |
| Model call failed (timeout) | 0 | 0 | 0 |  |

**Before repair**: 24 turns, 23 tool calls, 18 turns well-formed and correct (no failure of any class), 0 repair attempts.

**After repair**: 24 turns, 26 tool calls, 18 turns well-formed and correct (no failure of any class), 6 repair attempts.
