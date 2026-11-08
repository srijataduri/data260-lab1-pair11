import { configureStore } from "@reduxjs/toolkit";

import assistantReducer from "../features/assistant/assistantSlice";
import authReducer from "../features/auth/authSlice";
import jobsReducer from "../features/jobs/jobsSlice";
import applicationsReducer from "../features/applications/applicationsSlice";
import eventsReducer from "../features/events/eventsSlice";
import savedReducer from "../features/saved/savedSlice";

export const store = configureStore({
  reducer: {
    assistant: assistantReducer,
    auth: authReducer,
    jobs: jobsReducer,
    applications: applicationsReducer,
    events: eventsReducer,
    saved: savedReducer,
  },
});