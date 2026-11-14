import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { apiRequest } from "../api";

export const fetchMyApplications = createAsyncThunk(
  "applications/fetchMine",
  async () => apiRequest("/applications/me"),
);

export const fetchCompanyApplications = createAsyncThunk(
  "applications/fetchCompany",
  async () => apiRequest("/applications/company"),
);

export const submitApplication = createAsyncThunk(
  "applications/submit",
  async ({ jobId, data }) =>
    apiRequest(`/applications/jobs/${jobId}`, {
      method: "POST",
      body: JSON.stringify(data || {}),
    }),
);

export const updateApplicationStatus = createAsyncThunk(
  "applications/updateStatus",
  async ({ applicationId, status }) =>
    apiRequest(`/applications/${applicationId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
);

export const withdrawApplication = createAsyncThunk(
  "applications/withdraw",
  async (applicationId) =>
    apiRequest(`/applications/${applicationId}/withdraw`, {
      method: "POST",
    }),
);

const applicationsSlice = createSlice({
  name: "applications",
  initialState: {
    items: [],
    companyItems: [],
    status: "idle",
    error: null,
  },
  reducers: {
    clearApplications(state) {
      state.items = [];
      state.companyItems = [];
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchMyApplications.pending, (state) => {
        state.status = "loading";
      })
      .addCase(fetchMyApplications.fulfilled, (state, action) => {
        state.status = "succeeded";
        state.items = action.payload;
      })
      .addCase(fetchCompanyApplications.fulfilled, (state, action) => {
        state.companyItems = action.payload;
      })
      .addCase(submitApplication.fulfilled, (state, action) => {
        state.items.push(action.payload);
      })
      .addCase(updateApplicationStatus.fulfilled, (state, action) => {
        const index = state.companyItems.findIndex(
          (item) => item.id === action.payload.id,
        );
        if (index >= 0) state.companyItems[index] = action.payload;
      })
      .addCase(withdrawApplication.fulfilled, (state, action) => {
        const index = state.items.findIndex(
          (item) => item.id === action.payload.id,
        );
        if (index >= 0) state.items[index] = action.payload;
      })
      .addMatcher(
        (action) =>
          action.type.startsWith("applications/") &&
          action.type.endsWith("/rejected"),
        (state, action) => {
          state.status = "failed";
          state.error = action.error.message;
        },
      );
  },
});

export const { clearApplications } = applicationsSlice.actions;
export const selectApplications = (state) => state.applications.items;
export const selectCompanyApplications = (state) =>
  state.applications.companyItems;

export default applicationsSlice.reducer;