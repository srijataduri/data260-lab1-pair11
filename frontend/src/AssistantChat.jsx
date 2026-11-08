import { useEffect, useRef, useState } from "react";
import { useDispatch, useSelector } from "react-redux";

import {
  answerConfirmation,
  clearError,
  newConversation,
  restoreConversation,
  selectAssistant,
  selectBusy,
  selectContextPercent,
  selectContextWarning,
  sendMessage,
} from "./features/assistant/assistantSlice";

/**
 * Chat surface for the hand-built agent loop.
 *
 * Lab 2: the conversation lives in the Redux store (assistantSlice), not in
 * this component, so leaving the Assistant page and coming back keeps it.
 * Only the text being typed (draft) is local state.
 *
 * The confirmation flow is unchanged from Lab 1: a tool that writes never
 * runs on the first request; the server answers with `pending_confirmation`,
 * this component shows Save / Cancel, and only the click sends `confirm`.
 * While a confirmation is pending the composer is disabled.
 */
function AssistantChat({ onUnauthorized }) {
  const dispatch = useDispatch();
  const { turns, pending, error, conversationId, tokens } = useSelector(selectAssistant);
  const busy = useSelector(selectBusy);
  const percent = useSelector(selectContextPercent);
  const warning = useSelector(selectContextWarning);
  const [draft, setDraft] = useState("");
  const endRef = useRef(null);

  // After a page reload the store is empty but the id is in localStorage:
  // fetch the history back from the server.
  useEffect(() => {
    dispatch(restoreConversation());
  }, [dispatch]);

  useEffect(() => {
    if (error?.status === 401) {
      dispatch(clearError());
      onUnauthorized();
    }
  }, [error, dispatch, onUnauthorized]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [turns, pending, busy]);

  function send(event) {
    event.preventDefault();
    const message = draft.trim();
    if (!message || busy || pending) return;
    setDraft("");
    dispatch(sendMessage(message));
  }

  return (
    <section className="assistant-section">
      <div className="assistant-header">
        <h2>Career assistant</h2>
        {conversationId && (
          <button type="button" className="assistant-new" onClick={() => dispatch(newConversation())}
                  disabled={busy}>
            New conversation
          </button>
        )}
      </div>
      <p className="assistant-hint">
        Ask about jobs and events. Anything that saves to your list asks you
        first. Commands: /memory, /memory consolidate, /compact.
      </p>

      {percent !== null && (
        <div className={`assistant-context ${warning ? "assistant-context-warn" : ""}`}>
          <div className="assistant-context-bar">
            <span style={{ width: `${Math.min(percent, 100)}%` }} />
          </div>
          <span className="assistant-context-text">
            Context {percent}% of {tokens.context_window} tokens
            {" | "}last prompt {tokens.prompt_tokens}
            {" | "}used in this conversation {tokens.tokens_used_total}
          </span>
          {warning && <p className="assistant-context-warning">⚠ {warning}</p>}
        </div>
      )}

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
              <button type="button" onClick={() => dispatch(answerConfirmation(true))}>
                Save it
              </button>
              <button
                type="button"
                className="assistant-decline"
                onClick={() => dispatch(answerConfirmation(false))}
              >
                Cancel
              </button>
            </div>
          </div>
        )}

        <div ref={endRef} />
      </div>

      {error && error.status !== 401 && <p className="assistant-error">{error.detail}</p>}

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
