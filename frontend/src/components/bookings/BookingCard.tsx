import { Calendar, Hash } from "lucide-react";
import type { Booking } from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";
import { useCancelBookingMutation } from "@/api/bookingsApi";

interface BookingCardProps {
  booking: Booking;
}

const statusVariant: Record<string, "success" | "destructive" | "warning"> = {
  CONFIRMED: "success",
  CANCELLED: "destructive",
  PENDING: "warning",
};

export function BookingCard({ booking }: BookingCardProps) {
  const [cancel, { isLoading }] = useCancelBookingMutation();

  const date = new Date(booking.created_at).toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });

  return (
    <Card>
      <CardHeader>
        <div className="flex items-start justify-between gap-2">
          <CardTitle className="text-base font-mono text-sm">{booking.confirmation_no}</CardTitle>
          <Badge variant={statusVariant[booking.status]}>{booking.status}</Badge>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-1.5 text-sm text-muted-foreground">
        <span className="flex items-center gap-1.5">
          <Calendar className="h-3.5 w-3.5" />
          {date}
        </span>
        <span className="flex items-center gap-1.5">
          <Hash className="h-3.5 w-3.5" />
          {booking.currency} {Number(booking.amount).toLocaleString()}
        </span>
      </CardContent>
      <CardFooter className="justify-between">
        <span className="font-semibold">
          {booking.currency} {Number(booking.amount).toFixed(2)}
        </span>
        {booking.status === "CONFIRMED" && (
          <Button
            variant="destructive"
            size="sm"
            loading={isLoading}
            onClick={() => cancel(booking.booking_id)}
          >
            Cancel
          </Button>
        )}
      </CardFooter>
    </Card>
  );
}
