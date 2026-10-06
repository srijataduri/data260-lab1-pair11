"""Static checks on TOOL_SCHEMAS, then one live call per required test query."""
import json, sys
sys.path.insert(0, "backend")

from app.assistant.model_client import OllamaClient
from app.assistant.tools import TOOL_SCHEMAS, TOOL_REGISTRY

REQUIRED = {"get_student_preferences", "search_jobs", "get_job_details",
            "search_events", "save_job_or_event"}

names = [s["function"]["name"] for s in TOOL_SCHEMAS]
assert len(names) == len(set(names)), f"duplicate tool names: {names}"
assert set(names) == REQUIRED, f"missing or extra: {set(names) ^ REQUIRED}"
assert set(names) == set(TOOL_REGISTRY), "TOOL_SCHEMAS and TOOL_REGISTRY disagree"

for s in TOOL_SCHEMAS:
    f = s["function"]
    assert s["type"] == "function", f["name"]
    assert len(f["description"]) > 80, f"{f['name']}: description too thin"
    params = f["parameters"]
    assert params["type"] == "object", f["name"]
    assert "student_id" not in params["properties"], \
        f"{f['name']}: student_id must NOT be model-supplied"
    for pname, p in params["properties"].items():
        assert "type" in p, f"{f['name']}.{pname}: no type"
        assert p.get("description"), f"{f['name']}.{pname}: no description"
    for r in params.get("required", []):
        assert r in params["properties"], f"{f['name']}: required {r} not defined"
print(f"static checks passed: {len(TOOL_SCHEMAS)} tools")

PROMPTS = [
    ("1 my city",      "Find an internship in my city."),
    ("2 remote DS",    "Find a remote data science internship."),
    ("3 CS event",     "Find an event for computer science students next month."),
    ("4 save",         "Save job 7 for me."),
    ("5 absent",       "Any openings at Vertex Dynamics?"),
]
client = OllamaClient()
from app.assistant.prompts import baseline
SYSTEM = baseline()
for label, prompt in PROMPTS:
    r = client.complete(
        [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}],
        tools=TOOL_SCHEMAS,
    )
    picked = [(c.name, c.arguments) for c in r.tool_calls]
    print(f"\n{label}: {picked or 'NO CALL -> ' + r.content[:120]}")