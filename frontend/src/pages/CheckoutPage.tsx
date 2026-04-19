import { useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { useAppDispatch, useAppSelector } from "@/hooks";
import { clearBookingFlow } from "@/store/bookingSlice";
import { useConfirmBookingMutation } from "@/api/bookingsApi";
import { Input } from "@/components/ui/Input";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";

interface CheckoutForm {
  payment_method: string;
}

export function CheckoutPage() {
  const navigate = useNavigate();
  const dispatch = useAppDispatch();
  const { holdId, holdExpiresAt, selectedSeatIds } = useAppSelector((s) => s.booking);

  const { register, handleSubmit } = useForm<CheckoutForm>({
    defaultValues: { payment_method: "card_mock" },
  });

  const [confirm, { isLoading, error }] = useConfirmBookingMutation();

  if (!holdId) {
    navigate("/");
    return null;
  }

  const expiresAt = holdExpiresAt
    ? new Date(holdExpiresAt).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" })
    : null;

  const onSubmit = async (data: CheckoutForm) => {
    const idempotencyKey = `${holdId}-${Date.now()}`;
    const result = await confirm({
      hold_id: holdId,
      payment_method: data.payment_method,
      idempotency_key: idempotencyKey,
    });
    if ("data" in result) {
      dispatch(clearBookingFlow());
      navigate("/bookings");
    }
  };

  const apiError =
    error && "data" in error ? (error.data as { detail: string }).detail : null;

  return (
    <div className="flex min-h-[80vh] items-center justify-center px-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>Confirm booking</CardTitle>
          <CardDescription>
            {selectedSeatIds.length} seat{selectedSeatIds.length !== 1 ? "s" : ""} held
            {expiresAt ? ` · expires at ${expiresAt}` : ""}
          </CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4">
            <Input
              label="Payment method"
              {...register("payment_method")}
              placeholder="card_mock"
            />
            {apiError && <p className="text-sm text-destructive">{apiError}</p>}
            <Button type="submit" loading={isLoading} className="w-full">
              Pay & confirm
            </Button>
            <Button
              type="button"
              variant="ghost"
              className="w-full"
              onClick={() => navigate(-1)}
            >
              Back
            </Button>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
