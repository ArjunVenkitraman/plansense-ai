import { useMutation } from "@tanstack/react-query";
import { Link } from "react-router";
import { askForReset } from "../../api/auth";
import { Field } from "../../form";
import { Card, FormProblem } from "./AuthLayout";
import { useCheckedForm } from "../../validation";

export function ForgotPasswordPage() {
  const ask = useMutation({ mutationFn: askForReset });
  const { problems, submit } = useCheckedForm(({ email = "" }) => {
    if (!ask.isPending) ask.mutate(email);
  });

  if (ask.isSuccess)
    return (
      <Card title="Check your email">
        {/* The same words for every address, so this page does not reveal who has an account. */}
        <p role="status">
          If {ask.variables} has an account, a link is on its way. It works once, for 30 minutes.
        </p>
        <Link className="link" to="/sign-in">
          Back to sign in
        </Link>
      </Card>
    );

  return (
    <Card title="Forgot your password?">
      <p className="dim">We will send you a link to set a new one.</p>
      <form className="form" onSubmit={submit} noValidate>
        <Field
          label="Work email"
          name="email"
          type="email"
          autoComplete="username"
          required
          problem={problems.email}
        />
        <FormProblem error={ask.error} />
        <button className="btn pri" disabled={ask.isPending}>
          {ask.isPending ? "Sending…" : "Send the link"}
        </button>
      </form>
      <p className="alt">
        <Link className="link" to="/sign-in">
          Back to sign in
        </Link>
      </p>
    </Card>
  );
}
