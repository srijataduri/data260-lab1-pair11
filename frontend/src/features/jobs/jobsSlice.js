import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { apiRequest } from "../api";

export const fetchJobs = createAsyncThunk(
  "jobs/fetchJobs",
  async (query = "") =>
    apiRequest(`/jobs?page_size=20&q=${encodeURIComponent(query)}`),
);

export const fetchJob = createAsyncThunk(
  "jobs/fetchJob",
  async (jobId) => apiRequest(`/jobs/${jobId}`),
);

export const fetchCompanyProfile = createAsyncThunk(
  "jobs/fetchCompanyProfile",
  async () => apiRequest("/students/company/me/profile"),
);

export const fetchCompanyJobs = createAsyncThunk(
  "jobs/fetchCompanyJobs",
  async () => apiRequest("/jobs/company"),
);

const jobsSlice = createSlice({
  name: "jobs",
  initialState: {
    jobs: [],
    selectedJob: null,
    company: null,
    companyJobs: [],
    status: "idle",
    error: null,
  },
  reducers: {
    clearSelectedJob(state) {
      state.selectedJob = null;
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(fetchJobs.pending, (state) => {
        state.status = "loading";
      })
      .addCase(fetchJobs.fulfilled, (state, action) => {
        state.status = "succeeded";
        state.jobs = action.payload;
      })
      .addCase(fetchJobs.rejected, (state, action) => {
        state.status = "failed";
        state.error = action.error.message;
      })
      .addCase(fetchJob.fulfilled, (state, action) => {
        state.selectedJob = action.payload;
      })
      .addCase(fetchCompanyProfile.fulfilled, (state, action) => {
        state.company = action.payload;
      })
      .addCase(fetchCompanyJobs.fulfilled, (state, action) => {
        state.companyJobs = action.payload;
      });
  },
});

export const { clearSelectedJob } = jobsSlice.actions;
export const selectJobs = (state) => state.jobs.jobs;
export const selectSelectedJob = (state) => state.jobs.selectedJob;
export const selectCompany = (state) => state.jobs.company;

export default jobsSlice.reducer;