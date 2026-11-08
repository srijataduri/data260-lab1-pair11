/**
 * Assistant conversation slice (Lab 2, Part 4 - Xu).
 *
 * Before Lab 2 the chat kept its messages in AssistantChat's useState, so
 * leaving the Assistant page threw them away. Now they live in the Redux
 * store, which stays alive while the student uses other pages, and the
 * conversation id is also kept in localStorage so a page reload can fetch
 * the history back from the server (GET /assistant/chat/{id}).
 *
 * The server stays the source of truth for the history: the browser never
 * sends messages back, only the conversation id (see routers/assistant.py).
 */
import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";

// Same rule as the rest of the app: absolute URL in `npm run dev`, relative behind nginx in K8s
const API = import.meta.env.VITE_API_URL || "";
const STORAGE_KEY = "assistant_conversation_id";

function readStoredId() {
  try {
    return localStorage.getItem(STORAGE_KEY);
  } catch {
    return null;
  }
}

function storeId(id) {
  try {
    if (id) localStorage.setItem(STORAGE_KEY, id);
    else localStorage.removeItem(STORAGE_KEY);
  } catch {
    /* private mode: the chat still works for this page view */
  }
}

async function request(path, options, rejectWithValue) {
  const token = localStorage.getItem("access_token");
  let response;
  try {
    response = await fetch(`${API}${path}`, {
      ...options,
      headers: { "Content-Type": "application/json", Authorization: `Bearer ${token}` },
    });
  } catch {
    return rejectWithValue({ status: 0, detail: `Could not reach the API at ${API}. Is uvicorn running?` });
  }
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    return rejectWithValue({ status: response.status, detail: body.detail || "The assistant could not answer." });
  }
  return response.status === 204 ? null : response.json();
}

// ---------------------------------------------------------------- actions (thunks)

export const restoreConversation = createAsyncThunk(
  "assistant/restoreConversation",
  async (_, { getState, rejectWithValue }) => {
    const id = getState().assistant.conversationId;
    return request(`/assistant/chat/${id}`, { method: "GET" }, rejectWithValue);
  },
  // only when there is an id and nothing on screen yet
  { condition: (_, { getState }) => {
      const s = getState().assistant;
      return Boolean(s.conversationId) && s.turns.length === 0 && !s.restored && s.status !== "loading";
    } },
);

export const sendMessage = createAsyncThunk(
  "assistant/sendMessage",
  async (message, { getState, rejectWithValue }) =>
    request("/assistant/chat", {
      method: "POST",
      body: JSON.stringify({ message, conversation_id: getState().assistant.conversationId }),
    }, rejectWithValue),
);

export const answerConfirmation = createAsyncThunk(
  "assistant/answerConfirmation",
  async (approved, { getState, rejectWithValue }) =>
    request("/assistant/chat", {
      method: "POST",
      body: JSON.stringify({ confirm: approved, conversation_id: getState().assistant.conversationId }),
    }, rejectWithValue),
);

// ---------------------------------------------------------------- reducer

const initialState = {
  conversationId: readStoredId(),
  turns: [],            // [{ who: "you" | "assistant", text, tools }]
  pending: null,        // confirmation card, or null
  tokens: null,         // { prompt_tokens, context_percent, warning, warning_text, ... }
  status: "idle",       // "idle" | "loading"
  error: null,          // { status, detail } or null
  restored: false,
};

function applyReply(state, reply) {
  state.status = "idle";
  state.conversationId = reply.conversation_id;
  storeId(reply.conversation_id);
  if (reply.tokens) state.tokens = reply.tokens;
  if (reply.pending_confirmation) {
    state.pending = reply.pending_confirmation;
    return;
  }
  state.turns.push({ who: "assistant", text: reply.answer, tools: reply.tool_call_count });
}

function applyError(state, action) {
  state.status = "idle";
  state.error = action.payload || { status: 0, detail: "Something went wrong." };
  if (state.error.status === 404) {
    // conversation expired on the server: start clean instead of retrying a dead id
    state.conversationId = null;
    state.pending = null;
    storeId(null);
    state.error.detail = "That conversation expired. Ask again to start a new one.";
  }
}

const assistantSlice = createSlice({
  name: "assistant",
  initialState,
  reducers: {
    newConversation(state) {
      Object.assign(state, { ...initialState, conversationId: null, restored: true });
      storeId(null);
    },
    clearError(state) {
      state.error = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(restoreConversation.pending, (state) => { state.status = "loading"; })
      .addCase(restoreConversation.fulfilled, (state, action) => {
        state.status = "idle";
        state.restored = true;
        state.turns = action.payload.messages.map((m) => ({
          who: m.role === "user" ? "you" : "assistant", text: m.content, tools: 0,
        }));
        state.tokens = action.payload.tokens || null;
      })
      .addCase(restoreConversation.rejected, (state, action) => {
        state.restored = true;
        applyError(state, action);
      })

      .addCase(sendMessage.pending, (state, action) => {
        state.status = "loading";
        state.error = null;
        state.turns.push({ who: "you", text: action.meta.arg });   // show the question right away
      })
      .addCase(sendMessage.fulfilled, (state, action) => applyReply(state, action.payload))
      .addCase(sendMessage.rejected, applyError)

      .addCase(answerConfirmation.pending, (state) => {
        state.status = "loading";
        state.pending = null;
      })
      .addCase(answerConfirmation.fulfilled, (state, action) => applyReply(state, action.payload))
      .addCase(answerConfirmation.rejected, applyError);
  },
});

export const { newConversation, clearError } = assistantSlice.actions;
export default assistantSlice.reducer;

// ---------------------------------------------------------------- selectors

export const selectAssistant = (state) => state.assistant;
export const selectBusy = (state) => state.assistant.status === "loading";
export const selectContextPercent = (state) => state.assistant.tokens?.context_percent ?? null;
export const selectContextWarning = (state) =>
  state.assistant.tokens?.warning ? state.assistant.tokens.warning_text : null;
