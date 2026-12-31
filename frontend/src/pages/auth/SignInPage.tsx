import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation } from "react-router";
import { sendSignIn } from "../../api/auth";
import { Field, PasswordField } from "../../form";
import { setMe } from "../../me";
import { Card, FormProblem } from "./AuthLayout";
import { useCheckedForm } from "../../validation";

export function SignInPage() {
  const queryClient = useQueryClient();
  const { state } = useLocation();
  const signIn = useMutation({
    mutationFn: sendSignIn,
    onSuccess: (me) => setMe(queryClient, me),
  });
  const { problems, submit } = useCheckedForm(({ email = "", password = "" }) => {
    if (!signIn.isPending) signIn.mutate({ email, password });
  });

  return (
    <Card title="Sign in">
      <form className="form" onSubmit={submit} noValidate>
        <Field
          label="Work email"
          name="email"
          type="email"
          autoComplete="username"
          required
          problem={problems.email}
        />
        <PasswordField
          label="Password"
          name="password"
          autoComplete="current-password"
          required
          problem={problems.password}
        />
        <Link className="link forgot" to="/forgot-password">
          Forgot password?
        </Link>
        <FormProblem error={signIn.error} />
        <button className="btn pri" disabled={signIn.isPending}>
          {signIn.isPending ? "Signing in…" : "Sign in"}
        </button>
      </form>
      <p className="alt">
        New to PlanSense?{" "}
        <Link className="link" to="/create-account" state={state}>
          Create an account
        </Link>
      </p>
    </Card>
  );
}
