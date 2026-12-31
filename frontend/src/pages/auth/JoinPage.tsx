import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link, useLocation, useNavigate } from "react-router";
import { fetchInvite, sendJoin } from "../../api/auth";
import { Field, PasswordField } from "../../form";
import { setMe, useMe } from "../../me";
import { MIN_PASSWORD, PASSWORD_HINT, useCheckedForm } from "../../validation";
import { Card, FormProblem } from "./AuthLayout";

export function JoinPage() {
  const token = useLocation().hash.slice(1);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { data: me } = useMe();
  const { data: invite, error } = useQuery({
    queryKey: ["invite", token],
    queryFn: () => fetchInvite(token),
    retry: false,
    staleTime: Infinity,
  });
  const join = useMutation({
    mutationFn: sendJoin,
    onSuccess: async (person) => {
      await navigate("/");
      setMe(queryClient, person);
    },
  });
  const { problems, submit } = useCheckedForm(({ name = "", password = "" }) => {
    if (!join.isPending) join.mutate({ token, name, password });
  });

  if (error)
    return (
      <Card title="Join your team">
        <FormProblem error={error} />
        <Link className="link" to="/sign-in">
          Go to sign in
        </Link>
      </Card>
    );
  if (!invite)
    return (
      <Card title="Join your team">
        <p>Opening your invite…</p>
      </Card>
    );

  return (
    <Card title={`Join ${invite.company}`}>
      <p className="dim">You will join as a {invite.role}.</p>
      {me && (
        <p className="problem">
          You are signed in as {me.name}. Creating this account signs that person out here.
        </p>
      )}
      <form className="form" onSubmit={submit} noValidate>
        <Field
          label="Work email"
          name="email"
          type="email"
          autoComplete="username"
          value={invite.email}
          readOnly
        />
        <Field
          label="Your name"
          name="name"
          autoComplete="name"
          maxLength={100}
          required
          problem={problems.name}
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
        <FormProblem error={join.error} />
        <button className="btn pri" disabled={join.isPending}>
          {join.isPending ? "Joining…" : "Join the team"}
        </button>
      </form>
    </Card>
  );
}
