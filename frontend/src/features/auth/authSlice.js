import { createAsyncThunk, createSlice } from "@reduxjs/toolkit";
import { apiRequest } from "../api";

const savedToken = localStorage.getItem("access_token");

export const loginStudent = createAsyncThunk(
  "auth/loginStudent",
  async (credentials) => apiRequest("/auth/student/login", {
    method: "POST",
    body: JSON.stringify(credentials),
  }),
);

export const loginCompany = createAsyncThunk(
  "auth/loginCompany",
  async (credentials) => apiRequest("/auth/company/login", {
    method: "POST",
    body: JSON.stringify(credentials),
  }),
);

export const logout = createAsyncThunk(
  "auth/logout",
  async () => {
    const result = await apiRequest("/auth/logout", { method: "POST" });
    localStorage.removeItem("access_token");
    return result;
  },
);

const initialState = {
  token: savedToken,
  user: null,
  role: null,
  status: "idle",
  error: null,
};

const authSlice = createSlice({
  name: "auth",
  initialState,
  reducers: {
    clearAuth(state) {
      state.token = null;
      state.user = null;
      state.role = null;
      state.error = null;
      localStorage.removeItem("access_token");
    },
  },
  extraReducers: (builder) => {
    builder
      .addCase(loginStudent.pending, (state) => {
        state.status = "loading";
        state.error = null;
      })
      .addCase(loginCompany.pending, (state) => {
        state.status = "loading";
        state.error = null;
      })
      .addCase(loginStudent.fulfilled, (state, action) => {
        state.status = "succeeded";
        state.role = "student";
        state.token = action.payload.access_token;
        state.user = action.payload.user || action.payload;
        localStorage.setItem("access_token", action.payload.access_token);
      })
      .addCase(loginCompany.fulfilled, (state, action) => {
        state.status = "succeeded";
        state.role = "company";
        state.token = action.payload.access_token;
        state.user = action.payload.user || action.payload;
        localStorage.setItem("access_token", action.payload.access_token);
      })
      .addCase(loginStudent.rejected, (state, action) => {
        state.status = "failed";
        state.error = action.error.message;
      })
      .addCase(loginCompany.rejected, (state, action) => {
        state.status = "failed";
        state.error = action.error.message;
      })
      .addCase(logout.fulfilled, () => initialState)
      .addCase(logout.rejected, (state, action) => {
        state.error = action.error.message;
        state.token = null;
        localStorage.removeItem("access_token");
      });
  },
});

export const { clearAuth } = authSlice.actions;
export const selectAuth = (state) => state.auth;
export const selectIsAuthenticated = (state) => Boolean(state.auth.token);
export const selectAuthLoading = (state) => state.auth.status === "loading";

export default authSlice.reducer;