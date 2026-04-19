import { createSlice, type PayloadAction } from "@reduxjs/toolkit";

interface BookingFlowState {
  selectedEventId: string | null;
  selectedSeatIds: string[];
  holdId: string | null;
  holdExpiresAt: string | null;
}

const initialState: BookingFlowState = {
  selectedEventId: null,
  selectedSeatIds: [],
  holdId: null,
  holdExpiresAt: null,
};

const bookingSlice = createSlice({
  name: "booking",
  initialState,
  reducers: {
    selectEvent(state, action: PayloadAction<string>) {
      state.selectedEventId = action.payload;
      state.selectedSeatIds = [];
      state.holdId = null;
      state.holdExpiresAt = null;
    },
    toggleSeat(state, action: PayloadAction<string>) {
      const id = action.payload;
      const idx = state.selectedSeatIds.indexOf(id);
      if (idx === -1) {
        state.selectedSeatIds.push(id);
      } else {
        state.selectedSeatIds.splice(idx, 1);
      }
    },
    setHold(state, action: PayloadAction<{ holdId: string; expiresAt: string }>) {
      state.holdId = action.payload.holdId;
      state.holdExpiresAt = action.payload.expiresAt;
    },
    clearBookingFlow(state) {
      state.selectedEventId = null;
      state.selectedSeatIds = [];
      state.holdId = null;
      state.holdExpiresAt = null;
    },
  },
});

export const { selectEvent, toggleSeat, setHold, clearBookingFlow } = bookingSlice.actions;
export default bookingSlice.reducer;
