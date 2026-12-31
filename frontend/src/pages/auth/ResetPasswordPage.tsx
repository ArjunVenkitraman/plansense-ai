import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation } from "react-router";
import { sendNewPassword } from "../../api/auth";
import { PasswordField } from "../../form";
import { setMe } from "../../me";
import { MIN_PASSWORD, PASSWORD_HINT, useCheckedForm } from "../../validation";
import { Card, FormProblem } from "./AuthLayout";

export function ResetPasswordPage() {
  const token = useLocation().hash.slice(1);
  const queryClient = useQueryClient();
  const save = useMutation({
    mutationFn: sendNewPassword,
    // A new password signs out every device, this one too.
    onSuccess: () => setMe(queryClient, null),
  });
  const { problems, submit } = useCheckedForm(({ password = "" }) => {
    if (!save.isPending) save.mutate({ token, password });
  });

  if (save.isSuccess)
    return (
      <Card title="Your password is changed">
        <p role="status">You are signed out on every device. Sign in with your new password.</p>
        <Link className="btn pri" to="/sign-in">
          Sign in
        </Link>
      </Card>
    );

  return (
    <Card title="Set a new password">
      <form className="form" onSubmit={submit} noValidate>
        <PasswordField
          label="New password"
          name="password"
          autoComplete="new-password"
          minLength={MIN_PASSWORD}
          required
          hint={PASSWORD_HINT}
          problem={problems.password}
        />
        <FormProblem error={save.error} />
        <button className="btn pri" disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save the password"}
        </button>
      </form>
      <p className="alt">
        Link not working?{" "}
        <Link className="link" to="/forgot-password">
          Ask for a new one
        </Link>
      </p>
    </Card>
  );
}
