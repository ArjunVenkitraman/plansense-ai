import { cancelInvite, createInvite, listInvites, listMembers } from "./generated";
import type { Me, NewInvite } from "./generated";
import { toError } from "./problem";
import "./setup";

export const teamKeys = {
  members: ["team", "members"],
  invites: ["team", "invites"],
};

export async function fetchMembers() {
  const { data, error } = await listMembers();
  if (!data) throw toError(error, "The team could not be loaded.");
  return data;
}

export async function fetchInvites() {
  const { data, error } = await listInvites();
  if (!data) throw toError(error, "The invites could not be loaded.");
  return data;
}

export async function saveInvite(invite: NewInvite) {
  const { data, error } = await createInvite({ body: invite });
  if (!data) throw toError(error, "The invite could not be made. Check the email and try again.");
  return data;
}

export async function removeInvite(id: string) {
  const { error } = await cancelInvite({ path: { invite_id: id } });
  if (error !== undefined) throw toError(error, "The invite could not be cancelled.");
}

export const ROLES: Record<Me["role"], string> = {
  manager: "Manager",
  developer: "Developer",
  tester: "Tester",
};
