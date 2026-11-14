import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { apiRequest } from "../api";

export const fetchSavedItems = createAsyncThunk(
  "saved/fetch",
  async () => apiRequest("/students/me/saved"),
);

export const saveItem = createAsyncThunk(
  "saved/add",
  async (item) =>
    apiRequest("/students/me/saved", {
      method: "POST",
      body: JSON.stringify(item),
    }),
);

export const deleteSavedItem = createAsyncThunk(
  "saved/delete",
  async (itemId) =>
    apiRequest(`/students/me/saved/${itemId}`, {
      method: "DELETE",
    }),
);

const savedSlice = createSlice({
  name: "saved",
  initialState: {
    items: [],
    status: "idle",
    error: null,
  },
  reducers: {
    clearSavedItems(state) {
      state.items = [];
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchSavedItems.pending, (state) => {
        state.status = "loading";
      })
      .addCase(fetchSavedItems.fulfilled, (state, action) => {
        state.status = "succeeded";
        state.items = action.payload;
      })
      .addCase(saveItem.fulfilled, (state, action) => {
        state.items.push(action.payload);
      })
      .addCase(deleteSavedItem.fulfilled, (state, action) => {
        state.items = state.items.filter(
          (item) => item.id !== action.meta.arg,
        );
      })
      .addMatcher(
        (action) =>
          action.type.startsWith("saved/") &&
          action.type.endsWith("/rejected"),
        (state, action) => {
          state.status = "failed";
          state.error = action.error.message;
        },
      );
  },
});

export const { clearSavedItems } = savedSlice.actions;
export const selectSavedItems = (state) => state.saved.items;

export default savedSlice.reducer;