import { useEffect, useRef, useState } from "react";

const API = "http://127.0.0.1:9110";

/**
 * Chat surface for the hand-built agent loop.
 *
 * The one thing worth reading carefully is the confirmation flow. A tool
 * that writes to the database never runs on the first request: the server
 * answers with `pending_confirmation`, this component renders a card with
 * Save / Cancel, and only the click sends `confirm`. So the student's
 * approval is a separate deliberate act, not a sentence the model produced.
 *
 * While a confirmation is pending the composer is disabled. Letting the
 * student type a new question would leave an unanswered write sitting on
 * the server, and the next turn would silently resolve it one way or the
 * other.
 */
function AssistantChat({ onUnauthorized }) {
  const [turns, setTurns] = useState([]);
  const [draft, setDraft] = useState("");
  const [conversationId, setConversationId] = useState(null);
  const [pending, setPending] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, pending, busy]);

  async function post(body) {
    const token = localStorage.getItem("access_token");

    // A local 4B model answers in seconds once resident, but a cold load
    // after a restart can take minutes. Give up at three, with a reason,
    // rather than leaving the composer on "Thinking..." indefinitely.
    const abort = new AbortController();
    const timer = setTimeout(() => abort.abort(), 180000);

    let response;
    try {
      response = await fetch(`${API}/assistant/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ ...body, conversation_id: conversationId }),
        signal: abort.signal,
      });
    } catch (exc) {
      if (exc.name === "AbortError") {
        setError(
          "No answer after three minutes. The model is probably still " +
          "loading - check the uvicorn terminal, then try again."
        );
        return null;
      }
      // fetch rejects when the API is unreachable. Without this the
      // exception escaped and the composer stayed on "Thinking..." forever,
      // with nothing on screen to say why.
      setError(
        `Could not reach the API at ${API}. Is uvicorn running on port 9110?`
      );
      return null;
    } finally {
      clearTimeout(timer);
    }

    if (response.status === 401) {
      onUnauthorized();
      return null;
    }

    if (response.status === 404) {
      // The server restarted or the session expired. Start a clean one
      // rather than retrying against an id that no longer exists.
      setConversationId(null);
      setPending(null);
      setError("That conversation expired. Ask again to start a new one.");
      return null;
    }

    if (!response.ok) {
      const detail = await response.json().catch(() => ({}));
      setError(detail.detail || "The assistant could not answer.");
      return null;
    }

    return response.json();
  }

  async function send(event) {
    event.preventDefault();
    const message = draft.trim();
    if (!message || busy || pending) return;

    setTurns((t) => [...t, { who: "you", text: message }]);
    setDraft("");
    setError("");
    setBusy(true);

    try {
      const data = await post({ message });
      if (!data) return;

      setConversationId(data.conversation_id);

      if (data.pending_confirmation) {
        setPending(data.pending_confirmation);
        return;
      }

      setTurns((t) => [
        ...t,
        { who: "assistant", text: data.answer, tools: data.tool_call_count },
      ]);
    } finally {
      setBusy(false);
    }
  }

  async function answerConfirmation(approved) {
    setPending(null);
    setBusy(true);

    try {
      const data = await post({ confirm: approved });
      if (!data) return;

      setConversationId(data.conversation_id);
      setTurns((t) => [
        ...t,
        { who: "assistant", text: data.answer, tools: data.tool_call_count },
      ]);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="assistant-section">
      <h2>Career assistant</h2>
      <p className="assistant-hint">
        Ask about jobs and events. Anything that saves to your list asks you
        first.
      </p>

      <div className="assistant-log">
        {turns.length === 0 && !busy && (
          <p className="assistant-empty">
            Try &ldquo;find a remote analyst role&rdquo; or &ldquo;what events
            are coming up in Sunnyvale?&rdquo;
          </p>
        )}

        {turns.map((turn, index) => (
          <div key={index} className={`assistant-turn assistant-${turn.who}`}>
            <span className="assistant-who">
              {turn.who === "you" ? "You" : "Assistant"}
            </span>
            <p>{turn.text}</p>
            {turn.who === "assistant" && turn.tools > 0 && (
              <span className="assistant-tools">
                {turn.tools} tool {turn.tools === 1 ? "call" : "calls"}
              </span>
            )}
          </div>
        ))}

        {busy && <p className="assistant-busy">Thinking&hellip;</p>}

        {pending && (
          <div className="assistant-confirm">
            <p className="assistant-confirm-question">{pending.question}</p>
            <p className="assistant-confirm-detail">
              {pending.tool}({JSON.stringify(pending.arguments)})
            </p>
            <div className="assistant-confirm-actions">
              <button type="button" onClick={() => answerConfirmation(true)}>
                Save it
              </button>
              <button
                type="button"
                className="assistant-decline"
                onClick={() => answerConfirmation(false)}
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        <div ref={endRef} />
      </div>

      {error && <p className="assistant-error">{error}</p>}

      <form className="assistant-form" onSubmit={send}>
        <input
          type="text"
          value={draft}
          placeholder={
            pending ? "Answer the question above first" : "Ask about jobs or events"
          }
          onChange={(event) => setDraft(event.target.value)}
          disabled={busy || Boolean(pending)}
          maxLength={2000}
        />
        <button type="submit" disabled={busy || Boolean(pending) || !draft.trim()}>
          Send
        </button>
      </form>
    </section>
  );
}

export default AssistantChat;
