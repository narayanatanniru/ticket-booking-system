import { cn } from "@/lib/utils";
import type { Seat } from "@/api/types";
import { useAppDispatch, useAppSelector } from "@/hooks";
import { toggleSeat } from "@/store/bookingSlice";

interface SeatMapProps {
  seats: Seat[];
}

export function SeatMap({ seats }: SeatMapProps) {
  const dispatch = useAppDispatch();
  const selectedIds = useAppSelector((s) => s.booking.selectedSeatIds);

  const rows = seats.reduce<Record<string, Seat[]>>((acc, seat) => {
    (acc[seat.row_label] ??= []).push(seat);
    return acc;
  }, {});

  return (
    <div className="flex flex-col gap-3">
      {Object.entries(rows)
        .sort(([a], [b]) => a.localeCompare(b))
        .map(([row, rowSeats]) => (
          <div key={row} className="flex items-center gap-2">
            <span className="w-5 shrink-0 text-center text-xs font-semibold text-muted-foreground">
              {row}
            </span>
            <div className="flex flex-wrap gap-1.5">
              {rowSeats
                .sort((a, b) => a.seat_number - b.seat_number)
                .map((seat) => {
                  const isSelected = selectedIds.includes(seat.seat_id);
                  const unavailable = seat.status !== "AVAILABLE";

                  return (
                    <button
                      key={seat.seat_id}
                      disabled={unavailable}
                      onClick={() => dispatch(toggleSeat(seat.seat_id))}
                      title={`${row}${seat.seat_number} — £${seat.price} (${seat.category})`}
                      className={cn(
                        "h-8 w-8 rounded border text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed",
                        isSelected
                          ? "border-primary bg-primary text-primary-foreground"
                          : seat.status === "AVAILABLE"
                          ? "border-green-400 bg-green-100 text-green-700 hover:bg-green-200"
                          : seat.status === "HELD"
                          ? "border-yellow-400 bg-yellow-100 text-yellow-600"
                          : "border-border bg-muted text-muted-foreground",
                      )}
                    >
                      {seat.seat_number}
                    </button>
                  );
                })}
            </div>
          </div>
        ))}

      <div className="flex flex-wrap gap-4 pt-2 text-xs text-muted-foreground">
        {[
          { cls: "border-green-400 bg-green-100", label: "Available" },
          { cls: "border-primary bg-primary", label: "Selected" },
          { cls: "border-yellow-400 bg-yellow-100", label: "Held" },
          { cls: "border-border bg-muted", label: "Booked" },
        ].map(({ cls, label }) => (
          <span key={label} className="flex items-center gap-1.5">
            <span className={cn("h-3 w-3 rounded border", cls)} />
            {label}
          </span>
        ))}
      </div>
    </div>
  );
}
