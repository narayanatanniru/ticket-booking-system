import { useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { useRegisterMutation } from "@/api/authApi";
import { setCredentials } from "@/store/authSlice";
import { useAppDispatch, useAppSelector } from "@/hooks";
import { parseApiError } from "@/lib/apiError";
import { Input } from "@/components/ui/Input";
import { Button } from "@/components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/Card";

interface RegisterForm {
  full_name: string;
  email: string;
  password: string;
}


export function RegisterPage() {
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const token = useAppSelector((s) => s.auth.token);

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<RegisterForm>();

  const [registerUser, { isLoading, error }] = useRegisterMutation();

  useEffect(() => {
    if (token) navigate("/", { replace: true });
  }, [token, navigate]);

  const onSubmit = async (data: RegisterForm) => {
    const result = await registerUser(data);
    if ("data" in result && result.data) {
      dispatch(setCredentials({
        token: result.data.access_token,
        userId: result.data.user.user_id,
        email: result.data.user.email,
      }));
      navigate("/");
    }
  };


  return (
    <div className="flex min-h-[80vh] items-center justify-center px-4">
      <Card className="w-full max-w-sm">
        <CardHeader>
          <CardTitle>Create account</CardTitle>
          <CardDescription>Get started with ticket booking.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4">
            <Input
              label="Full name"
              autoComplete="name"
              error={errors.full_name?.message}
              {...register("full_name", { required: "Full name is required" })}
            />
            <Input
              label="Email"
              type="email"
              autoComplete="email"
              error={errors.email?.message}
              {...register("email", { required: "Email is required" })}
            />
            <Input
              label="Password"
              type="password"
              autoComplete="new-password"
              error={errors.password?.message}
              {...register("password", {
                required: "Password is required",
                minLength: { value: 8, message: "Minimum 8 characters" },
              })}
            />
            {parseApiError(error) && (
              <p className="text-sm text-destructive">{parseApiError(error)}</p>
            )}
            <Button type="submit" loading={isLoading} className="mt-1 w-full">
              Create account
            </Button>
            <p className="text-center text-sm text-muted-foreground">
              Already have an account?{" "}
              <Link to="/login" className="text-primary hover:underline">
                Sign in
              </Link>
            </p>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
