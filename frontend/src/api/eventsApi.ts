import { createApi } from "@reduxjs/toolkit/query/react";
import { baseQuery } from "./baseQuery";
import type { Event, Seat } from "./types";

export const eventsApi = createApi({
  reducerPath: "eventsApi",
  baseQuery,
  tagTypes: ["Events", "Seats"],
  endpoints: (builder) => ({
    listEvents: builder.query<Event[], void>({
      query: () => "/events",
      providesTags: ["Events"],
    }),
    getEvent: builder.query<Event, string>({
      query: (eventId) => `/events/${eventId}`,
      providesTags: (_result, _err, id) => [{ type: "Events", id }],
    }),
    getSeats: builder.query<Seat[], string>({
      query: (eventId) => `/events/${eventId}/seats`,
      providesTags: (_result, _err, id) => [{ type: "Seats", id }],
    }),
  }),
});

export const { useListEventsQuery, useGetEventQuery, useGetSeatsQuery } = eventsApi;
