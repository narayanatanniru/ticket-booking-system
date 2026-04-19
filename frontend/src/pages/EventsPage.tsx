import { useListEventsQuery } from "@/api/eventsApi";
import { EventCard } from "@/components/events/EventCard";
import { Spinner } from "@/components/ui/Spinner";

export function EventsPage() {
  const { data: events, isLoading, error } = useListEventsQuery();

  if (isLoading) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center">
        <Spinner />
      </div>
    );
  }

  if (error || !events) {
    return (
      <div className="flex min-h-[60vh] items-center justify-center text-sm text-muted-foreground">
        Failed to load events. Please try again.
      </div>
    );
  }

  const activeEvents = events.filter((e) => e.status === "ACTIVE" || e.status === "ON_SALE");

  return (
    <div className="mx-auto max-w-5xl px-4 py-8">
      <h1 className="mb-6 text-2xl font-bold tracking-tight">Upcoming Events</h1>
      {activeEvents.length === 0 ? (
        <p className="text-muted-foreground">No events available right now.</p>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {activeEvents.map((event) => (
            <EventCard key={event.event_id} event={event} />
          ))}
        </div>
      )}
    </div>
  );
}
