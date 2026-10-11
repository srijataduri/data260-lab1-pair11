# Tool-call reliability

Generated 2026-10-10 18:23, model qwen3:4b. Both passes run the same 24 assistant turns; the only difference is `run_assistant(repair=...)`.

| Failure mode | Before repair | After repair | Still unresolved after repair | Example |
| --- | --- | --- | --- | --- |
| Malformed arguments | - | 0 | 0 |  |
| Unknown tool name | - | 0 | 0 |  |
| Text where a call was required | - | 0 | 0 |  |
| Chain lost after two or more steps | - | 0 | 0 |  |
| Model call failed (timeout) | - | 0 | 0 |  |

**After repair**: 11 turns, 12 tool calls, 10 turns well-formed and correct (no failure of any class), 0 repair attempts.
