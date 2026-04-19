import { useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { useLoginMutation } from "@/api/authApi";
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

interface LoginForm {
  email: string;
  password: string;
}

export function LoginPage() {
  const dispatch = useAppDispatch();
  const navigate = useNavigate();
  const token = useAppSelector((s) => s.auth.token);

  const { register, handleSubmit, formState: { errors } } = useForm<LoginForm>();
  const [login, { isLoading, error }] = useLoginMutation();

  useEffect(() => {
    if (token) navigate("/", { replace: true });
  }, [token, navigate]);

  const onSubmit = async (data: LoginForm) => {
    const result = await login(data);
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
          <CardTitle>Sign in</CardTitle>
          <CardDescription>Welcome back — enter your credentials.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4">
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
              autoComplete="current-password"
              error={errors.password?.message}
              {...register("password", { required: "Password is required" })}
            />
            {parseApiError(error) && (
              <p className="text-sm text-destructive">{parseApiError(error)}</p>
            )}
            <Button type="submit" loading={isLoading} className="mt-1 w-full">
              Sign in
            </Button>
            <p className="text-center text-sm text-muted-foreground">
              No account?{" "}
              <Link to="/register" className="text-primary hover:underline">
                Register
              </Link>
            </p>
          </form>
        </CardContent>
      </Card>
    </div>
  );
}
