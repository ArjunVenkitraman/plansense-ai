import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation } from "react-router";
import { sendSignUp } from "../../api/auth";
import { Field, PasswordField } from "../../form";
import { setMe } from "../../me";
import { MIN_PASSWORD, PASSWORD_HINT, useCheckedForm } from "../../validation";
import { Card, FormProblem } from "./AuthLayout";

export function CreateAccountPage() {
  const queryClient = useQueryClient();
  const { state } = useLocation();
  const signUp = useMutation({
    mutationFn: sendSignUp,
    onSuccess: (me) => setMe(queryClient, me),
  });
  const { problems, submit } = useCheckedForm(
    ({ name = "", company = "", email = "", password = "" }) => {
      if (!signUp.isPending) signUp.mutate({ name, company, email, password });
    },
  );

  return (
    <Card title="Create your account">
      <p className="dim">
        This starts a new company, and you are its manager. To join an existing company, ask its
        manager for an invite link.
      </p>
      <form className="form" onSubmit={submit} noValidate>
        <Field
          label="Your name"
          name="name"
          autoComplete="name"
          maxLength={100}
          required
          problem={problems.name}
        />
        <Field
          label="Company name"
          name="company"
          autoComplete="organization"
          maxLength={100}
          required
          problem={problems.company}
        />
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
          autoComplete="new-password"
          minLength={MIN_PASSWORD}
          required
          hint={PASSWORD_HINT}
          problem={problems.password}
        />
        <FormProblem error={signUp.error} />
        <button className="btn pri" disabled={signUp.isPending}>
          {signUp.isPending ? "Creating…" : "Create account"}
        </button>
      </form>
      <p className="alt">
        Already have an account?{" "}
        <Link className="link" to="/sign-in" state={state}>
          Sign in
        </Link>
      </p>
    </Card>
  );
}
