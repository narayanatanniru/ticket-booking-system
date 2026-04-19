import { useParams, useNavigate } from "react-router-dom";
import { MapPin, Calendar } from "lucide-react";
import { useGetEventQuery, useGetSeatsQuery } from "@/api/eventsApi";
import { useCreateHoldMutation } from "@/api/bookingsApi";
import { useAppDispatch, useAppSelector } from "@/hooks";
import { selectEvent, setHold } from "@/store/bookingSlice";
import { SeatMap } from "@/components/events/SeatMap";
import { Button } from "@/components/ui/Button";
import { Badge } from "@/components/ui/Badge";
import { Spinner } from "@/components/ui/Spinner";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";

export function EventDetailPage() {
  const { eventId } = useParams<{ eventId: string }>();
  const navigate = useNavigate();
  const dispatch = useAppDispatch();

  const { data: event, isLoading: eventLoading } = useGetEventQuery(eventId!);
  const { data: seats, isLoading: seatsLoading } = useGetSeatsQuery(eventId!);
  const [createHold, { isLoading: holdLoading, error: holdError }] = useCreateHoldMutation();

  const selectedSeatIds = useAppSelector((s) => s.booking.selectedSeatIds);
  const currentEventId = useAppSelector((s) => s.booking.selectedEventId);

  if (currentEventId !== eventId) {
    dispatch(selectEvent(eventId!));
  }

  if (eventLoading || seatsLoading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <Spinner />
      </div>
    );
  }

  if (!event || !seats) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-muted-foreground">
        Event not found.
      </div>
    );
  }

  const date = new Date(event.event_date).toLocaleDateString("en-GB", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  const handleHold = async () => {
    if (selectedSeatIds.length === 0) return;
    const result = await createHold({ event_id: event.event_id, seat_ids: selectedSeatIds });
    if ("data" in result && result.data) {
      dispatch(setHold({ holdId: result.data.hold_id, expiresAt: result.data.expires_at }));
      navigate("/checkout");
    }
  };

  const holdApiError =
    holdError && "data" in holdError
      ? (holdError.data as { detail: string }).detail
      : null;

  const selectedTotal = seats
    .filter((s) => selectedSeatIds.includes(s.seat_id))
    .reduce((sum, s) => sum + Number(s.price), 0);

  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <div className="mb-6">
        <h1 className="text-2xl font-bold tracking-tight">{event.name}</h1>
        <p className="mt-1 text-muted-foreground">{event.description}</p>
        <div className="mt-3 flex flex-wrap gap-4 text-sm text-muted-foreground">
          <span className="flex items-center gap-1.5">
            <MapPin className="h-4 w-4" /> {event.venue}
          </span>
          <span className="flex items-center gap-1.5">
            <Calendar className="h-4 w-4" /> {date}
          </span>
          <Badge variant={event.available_seats === 0 ? "destructive" : "success"}>
            {event.available_seats} seats available
          </Badge>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-[1fr_280px]">
        <Card>
          <CardHeader>
            <CardTitle className="text-base">Select your seats</CardTitle>
          </CardHeader>
          <CardContent>
            <SeatMap seats={seats} />
          </CardContent>
        </Card>

        <Card className="h-fit">
          <CardHeader>
            <CardTitle className="text-base">Order summary</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {selectedSeatIds.length === 0 ? (
              <p className="text-sm text-muted-foreground">No seats selected.</p>
            ) : (
              <div className="flex flex-col gap-1 text-sm">
                <div className="flex justify-between">
                  <span>{selectedSeatIds.length} seat{selectedSeatIds.length !== 1 ? "s" : ""}</span>
                  <span className="font-semibold">£{selectedTotal.toFixed(2)}</span>
                </div>
              </div>
            )}
            {holdApiError && (
              <p className="text-xs text-destructive">{holdApiError}</p>
            )}
            <Button
              onClick={handleHold}
              loading={holdLoading}
              disabled={selectedSeatIds.length === 0}
              className="w-full"
            >
              Hold seats
            </Button>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
