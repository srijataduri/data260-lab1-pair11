import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { apiRequest } from "../api";

export const fetchEvents = createAsyncThunk(
  "events/fetchEvents",
  async () => apiRequest("/events?page_size=20"),
);

export const registerForEvent = createAsyncThunk(
  "events/register",
  async (eventId) =>
    apiRequest(`/events/${eventId}/register`, {
      method: "POST",
      body: JSON.stringify({}),
    }),
);

export const fetchCompanyEvents = createAsyncThunk(
  "events/fetchCompanyEvents",
  async () => apiRequest("/events/company"),
);

const eventsSlice = createSlice({
  name: "events",
  initialState: {
    items: [],
    registrations: [],
    companyItems: [],
    status: "idle",
    error: null,
  },
  reducers: {
    clearEvents(state) {
      state.items = [];
      state.registrations = [];
      state.companyItems = [];
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchEvents.pending, (state) => {
        state.status = "loading";
      })
      .addCase(fetchEvents.fulfilled, (state, action) => {
        state.status = "succeeded";
        state.items = action.payload;
      })
      .addCase(registerForEvent.fulfilled, (state, action) => {
        state.registrations.push(action.payload);
      })
      .addCase(fetchCompanyEvents.fulfilled, (state, action) => {
        state.companyItems = action.payload;
      })
      .addMatcher(
        (action) =>
          action.type.startsWith("events/") &&
          action.type.endsWith("/rejected"),
        (state, action) => {
          state.status = "failed";
          state.error = action.error.message;
        },
      );
  },
});

export const { clearEvents } = eventsSlice.actions;
export const selectEvents = (state) => state.events.items;
export const selectRegistrations = (state) => state.events.registrations;

export default eventsSlice.reducer;