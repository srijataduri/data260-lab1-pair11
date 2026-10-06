"""Does qwen3:8b actually return tool_calls through Ollama? Run this first.

    ollama serve            # in its own terminal
    python scripts/ollama_probe.py
"""

import sys

sys.path.insert(0, "backend")

from app.assistant.model_client import OllamaClient  # noqa: E402

PROBE_TOOL = {
    "type": "function",
    "function": {
        "name": "search_jobs",
        "description": "Search job postings. Use when the student asks about jobs or internships.",
        "parameters": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City to search in."},
                "category": {
                    "type": "string",
                    "enum": ["full time", "part time", "on campus", "internship"],
                    "description": "Employment category.",
                },
            },
            "required": [],
        },
    },
}

if __name__ == "__main__":
    client = OllamaClient()
    response = client.complete(
        messages=[
            {"role": "system", "content": "You help students find jobs. Use tools when relevant."},
            {"role": "user", "content": "Find me an internship in Sunnyvale."},
        ],
        tools=[PROBE_TOOL],
    )
    print("content :", repr(response.content))
    print("calls   :", response.tool_calls)
    print("has <think> leaking:", "<think>" in (response.raw.get("message", {}).get("content") or ""))
