export interface User {
  user_id: string;
  email: string;
  full_name: string;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}


export interface Event {
  event_id: string;
  name: string;
  description: string;
  venue: string;
  event_date: string;
  total_seats: number;
  available_seats: number;
  base_price?: number;
  status: "ON_SALE" | "ACTIVE" | "CANCELLED" | "COMPLETED" | "SOLD_OUT";
}

export type SeatStatus = "AVAILABLE" | "HELD" | "BOOKED";

export interface Seat {
  seat_id: string;
  event_id: string;
  row_label: string;
  seat_number: number;
  category: string;
  price: number | string;
  status: SeatStatus;
}

export type BookingStatus = "CONFIRMED" | "CANCELLED" | "PENDING";

export interface Booking {
  booking_id: string;
  event_id: string;
  hold_id: string;
  payment_id: string;
  amount: string;
  currency: string;
  status: BookingStatus;
  confirmation_no: string;
  created_at: string;
}

export interface HoldResponse {
  hold_id: string;
  seat_ids: string[];
  expires_at: string;
  event_id: string;
}

export interface ConfirmBookingRequest {
  hold_id: string;
  payment_method: string;
  idempotency_key: string;
}

export interface ApiError {
  detail: string;
}
