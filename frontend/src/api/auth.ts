import {
  forgotPassword,
  getMe,
  join,
  openInvite,
  resetPassword,
  signIn,
  signOut,
  signUp,
} from "./generated";
import type { Join, NewPassword, SignIn, SignUp } from "./generated";
import { toError } from "./problem";
import "./setup";

const NOT_NOW = "PlanSense cannot be reached. Please try again.";
const CHECK = "Something is not right. Check what you typed and try again.";

/** 422 means that the API refused a field, for example an email that cannot exist. */
const fallback = (response?: Response) => (response?.status === 422 ? CHECK : NOT_NOW);

/** The signed-in person, or null when nobody is signed in. */
export async function fetchMe() {
  const { data, error, response } = await getMe();
  if (data) return data;
  if (response?.status === 401) return null;
  throw toError(error, NOT_NOW);
}

export async function sendSignIn(form: SignIn) {
  const { data, error, response } = await signIn({ body: form });
  if (!data) throw toError(error, fallback(response));
  return data;
}

export async function sendSignUp(form: SignUp) {
  const { data, error, response } = await signUp({ body: form });
  if (!data) throw toError(error, fallback(response));
  return data;
}

export async function sendSignOut() {
  const { error } = await signOut();
  if (error !== undefined) throw toError(error, NOT_NOW);
}

export async function askForReset(email: string) {
  const { error, response } = await forgotPassword({ body: { email } });
  if (error !== undefined) throw toError(error, fallback(response));
}

export async function sendNewPassword(form: NewPassword) {
  const { error, response } = await resetPassword({ body: form });
  if (error !== undefined) throw toError(error, fallback(response));
}

export async function fetchInvite(token: string) {
  const { data, error } = await openInvite({ body: { token } });
  if (!data) throw toError(error, NOT_NOW);
  return data;
}

export async function sendJoin(form: Join) {
  const { data, error, response } = await join({ body: form });
  if (!data) throw toError(error, fallback(response));
  return data;
}
