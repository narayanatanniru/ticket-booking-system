import { createApi } from "@reduxjs/toolkit/query/react";
import { baseQuery } from "./baseQuery";
import type { Booking, ConfirmBookingRequest, HoldResponse } from "./types";

export const bookingsApi = createApi({
  reducerPath: "bookingsApi",
  baseQuery,
  tagTypes: ["Bookings"],
  endpoints: (builder) => ({
    createHold: builder.mutation<HoldResponse, { event_id: string; seat_ids: string[] }>({
      query: (body) => ({ url: "/bookings/hold", method: "POST", body }),
    }),
    confirmBooking: builder.mutation<Booking, ConfirmBookingRequest>({
      query: (body) => ({ url: "/bookings/confirm", method: "POST", body }),
      invalidatesTags: ["Bookings"],
    }),
    listMyBookings: builder.query<Booking[], void>({
      query: () => "/bookings/me",
      providesTags: ["Bookings"],
    }),
    cancelBooking: builder.mutation<void, string>({
      query: (bookingId) => ({ url: `/bookings/${bookingId}`, method: "DELETE" }),
      invalidatesTags: ["Bookings"],
    }),
  }),
});

export const {
  useCreateHoldMutation,
  useConfirmBookingMutation,
  useListMyBookingsQuery,
  useCancelBookingMutation,
} = bookingsApi;
