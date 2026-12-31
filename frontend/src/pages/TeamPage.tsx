import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { NewInvite } from "../api/generated";
import { fetchInvites, fetchMembers, removeInvite, ROLES, saveInvite, teamKeys } from "../api/team";
import { formatDate } from "../dates";
import { Field } from "../form";
import { useMe } from "../me";
import { useCheckedForm } from "../validation";

export function TeamPage() {
  const { data: me } = useMe();
  const { data: members, error } = useQuery({
    queryKey: teamKeys.members,
    queryFn: fetchMembers,
  });

  return (
    <main>
      <div className="title">
        <h1>Team</h1>
      </div>
      <section className="pane glass">
        <h2>People in {me?.company}</h2>
        {error && <p role="alert">{error.message}</p>}
        <ul>
          {members?.map((member) => (
            <li key={member.id}>
              <span className="who">
                <b>{member.name}</b>
                <small>{member.email}</small>
              </span>
              <span className="pill">{ROLES[member.role]}</span>
            </li>
          ))}
        </ul>
      </section>
      {me?.role === "manager" && <Invites />}
    </main>
  );
}

function Invites() {
  const queryClient = useQueryClient();
  const refresh = () => queryClient.invalidateQueries({ queryKey: teamKeys.invites });
  const { data: invites, error } = useQuery({ queryKey: teamKeys.invites, queryFn: fetchInvites });
  const save = useMutation({ mutationFn: saveInvite, onSuccess: refresh });
  const cancel = useMutation({
    mutationFn: removeInvite,
    onSuccess: () => {
      save.reset(); // the link on the screen may be the one that was cancelled
      return refresh();
    },
  });
  const { problems, submit } = useCheckedForm(({ email = "", role }) => {
    if (!save.isPending) save.mutate({ email, role: role as NewInvite["role"] });
  });
  const problem = save.error ?? cancel.error ?? error;

  return (
    <section className="pane glass">
      <h2>Invite someone</h2>
      <p className="dim">You get a link to send to them. It works once, for 7 days.</p>
      <form className="invite" onSubmit={submit} noValidate>
        <Field label="Email" name="email" type="email" required problem={problems.email} />
        <label className="f">
          Role
          <select name="role" defaultValue="developer">
            {Object.entries(ROLES).map(([role, name]) => (
              <option key={role} value={role}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <button className="btn pri" disabled={save.isPending}>
          {save.isPending ? "Making…" : "Make a link"}
        </button>
      </form>
      {problem && (
        <p className="problem" role="alert">
          {problem.message}
        </p>
      )}
      {save.data && (
        <InviteLink key={save.data.link} link={save.data.link} email={save.variables.email} />
      )}
      {invites && invites.length > 0 && (
        <>
          <h3>Waiting to join</h3>
          <ul>
            {invites.map((invite) => (
              <li key={invite.id}>
                <span className="who">
                  <b>{invite.email}</b>
                  <small>
                    {ROLES[invite.role]}, until {formatDate(invite.expires_at.slice(0, 10))}
                  </small>
                </span>
                <button
                  className="link"
                  aria-label={`Cancel the invite for ${invite.email}`}
                  onClick={() => cancel.mutate(invite.id)}
                  disabled={cancel.isPending}
                >
                  Cancel
                </button>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}

function InviteLink({ link, email }: { link: string; email: string }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    // The browser can refuse. The link is still there to select and copy by hand.
    await navigator.clipboard.writeText(link).then(
      () => setCopied(true),
      () => setCopied(false),
    );
  }

  return (
    <div className="copy">
      <Field
        label={`Link for ${email}`}
        hint="Copy it now. It cannot be shown again."
        value={link}
        readOnly
        onFocus={(event) => event.target.select()}
      >
        <button type="button" className="btn" onClick={copy}>
          {copied ? "Copied" : "Copy link"}
        </button>
      </Field>
    </div>
  );
}
