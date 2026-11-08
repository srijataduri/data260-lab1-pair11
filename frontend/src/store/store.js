/**
 * The one Redux store for the app (Lab 2, Part 4).
 * Srija's slices (auth, jobs/companies, applications, events, saved items)
 * are added to `reducer` next to `assistant`.
 */
import { configureStore } from "@reduxjs/toolkit";

import assistantReducer from "../features/assistant/assistantSlice";
import authReducer from "../features/auth/authSlice";

export const store = configureStore({
  reducer: {
    assistant: assistantReducer,
    auth: authReducer,
  },
});