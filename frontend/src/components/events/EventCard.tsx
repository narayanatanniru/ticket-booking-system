import { useNavigate } from "react-router-dom";
import { MapPin, Calendar } from "lucide-react";
import type { Event } from "@/api/types";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";

interface EventCardProps {
  event: Event;
}

export function EventCard({ event }: EventCardProps) {
  const navigate = useNavigate();

  const date = new Date(event.event_date).toLocaleDateString("en-GB", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  const isSoldOut = event.available_seats === 0;

  return (
    <Card className="flex flex-col">
      <CardHeader>
        <div className="flex items-start justify-between gap-2">
          <CardTitle className="line-clamp-1">{event.name}</CardTitle>
          <Badge
            variant={isSoldOut ? "destructive" : event.available_seats < 10 ? "warning" : "success"}
          >
            {isSoldOut ? "Sold out" : `${event.available_seats} left`}
          </Badge>
        </div>
        <CardDescription className="line-clamp-2">{event.description}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-1.5 text-sm text-muted-foreground">
        <span className="flex items-center gap-1.5">
          <MapPin className="h-3.5 w-3.5" />
          {event.venue}
        </span>
        <span className="flex items-center gap-1.5">
          <Calendar className="h-3.5 w-3.5" />
          {date}
        </span>
      </CardContent>
      <CardFooter className="mt-auto justify-between">
        {event.base_price != null && (
          <span className="text-sm font-semibold">from £{event.base_price.toFixed(2)}</span>
        )}
        <Button
          size="sm"
          disabled={isSoldOut}
          onClick={() => navigate(`/events/${event.event_id}`)}
        >
          {isSoldOut ? "Sold out" : "Select seats"}
        </Button>
      </CardFooter>
    </Card>
  );
}
