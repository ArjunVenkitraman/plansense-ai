import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import {
  forgotPassword,
  getMe,
  join,
  listMembers,
  listProjects,
  openInvite,
  resetPassword,
  signIn,
  signOut,
  signUp,
} from "../../api/generated";
import { App } from "../../App";
import { DEVELOPER, MANAGER } from "../../test-people";

vi.mock("../../api/generated");

const PASSWORD = "tea in the morning";
const nobody = { error: {}, response: { status: 401 } } as never;

beforeEach(() => {
  vi.mocked(getMe).mockResolvedValue(nobody);
  vi.mocked(listProjects).mockResolvedValue({ data: [] } as never);
  vi.mocked(listMembers).mockResolvedValue({ data: [MANAGER] } as never);
  vi.mocked(signIn).mockResolvedValue({ data: MANAGER } as never);
});
afterEach(() => vi.resetAllMocks());

function open(address: string) {
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <MemoryRouter initialEntries={[address]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const type = (label: string, text: string) => userEvent.type(screen.getByLabelText(label), text);
const press = (name: string) => userEvent.click(screen.getByRole("button", { name }));

test("asks to sign in first, and then opens the page the person wanted", async () => {
  open("/team");
  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeVisible();
  expect(listMembers).not.toHaveBeenCalled();

  await type("Work email", "meera@example.com");
  await type("Password", PASSWORD);
  await press("Sign in");

  expect(await screen.findByRole("heading", { name: "People in G2T" })).toBeVisible();
  expect(signIn).toHaveBeenCalledExactlyOnceWith({
    body: { email: "meera@example.com", password: PASSWORD },
  });
});

test("shows a wrong password, and keeps the email", async () => {
  vi.mocked(signIn).mockResolvedValue({
    error: { detail: "Email or password is wrong." },
  } as never);
  open("/sign-in");
  await type("Work email", "meera@example.com");
  await type("Password", "wrong");
  await press("Sign in");

  expect(await screen.findByRole("alert")).toHaveTextContent("Email or password is wrong.");
  expect(screen.getByLabelText("Work email")).toHaveValue("meera@example.com");
});

test("names each empty or wrong field and does not call the API", async () => {
  open("/sign-in");
  await press("Sign in");

  const email = screen.getByLabelText("Work email");
  expect(email).toHaveFocus();
  expect(email).toHaveAccessibleDescription("Enter work email.");
  expect(screen.getByLabelText("Password")).toHaveAccessibleDescription("Enter password.");

  await type("Work email", "meera");
  await press("Sign in");
  expect(email).toHaveAccessibleDescription(/Enter an email address/);
  expect(signIn).not.toHaveBeenCalled();
});

test("cannot be sent twice while it is working", async () => {
  vi.mocked(signIn).mockReturnValue(new Promise(() => {}) as never);
  open("/sign-in");
  await type("Work email", "meera@example.com");
  await type("Password", `${PASSWORD}{Enter}`); // the keyboard is enough

  expect(await screen.findByRole("button", { name: "Signing in…" })).toBeDisabled();
  await type("Password", "{Enter}");
  expect(signIn).toHaveBeenCalledOnce();
});

test("can show the password", async () => {
  open("/sign-in");
  const password = screen.getByLabelText("Password");
  expect(password).toHaveAttribute("type", "password");

  await press("Show password");
  expect(password).toHaveAttribute("type", "text");
  await press("Hide password");
  expect(password).toHaveAttribute("type", "password");
});

test("creates an account and opens the projects", async () => {
  vi.mocked(signUp).mockResolvedValue({ data: MANAGER } as never);
  open("/create-account");
  await type("Your name", "Meera");
  await type("Company name", "G2T");
  await type("Work email", "meera@example.com");
  await type("Password", "short");
  await press("Create account");
  expect(screen.getByLabelText("Password")).toHaveAccessibleDescription(
    "Use 15 characters or more.",
  );
  expect(signUp).not.toHaveBeenCalled();

  await type("Password", " but now long enough");
  await press("Create account");

  expect(await screen.findByRole("heading", { name: "Projects" })).toBeVisible();
});

test("forgot password never says whether the email has an account", async () => {
  vi.mocked(forgotPassword).mockResolvedValue({ data: null } as never);
  open("/forgot-password");
  await type("Work email", "meera@example.com");
  await press("Send the link");

  expect(await screen.findByRole("status")).toHaveTextContent(
    "If meera@example.com has an account, a link is on its way.",
  );
});

test("sets a new password with the token from the link", async () => {
  vi.mocked(resetPassword).mockResolvedValue({ data: {} } as never);
  open("/reset-password#secret-token");
  await type("New password", PASSWORD);
  await press("Save the password");

  expect(await screen.findByRole("status")).toHaveTextContent("Sign in with your new password.");
  expect(resetPassword).toHaveBeenCalledWith({
    body: { token: "secret-token", password: PASSWORD },
  });
});

test("joins a team from an invite", async () => {
  vi.mocked(openInvite).mockResolvedValue({
    data: { company: "G2T", email: "sana@example.com", role: "developer" },
  } as never);
  vi.mocked(join).mockResolvedValue({ data: DEVELOPER } as never);
  open("/join#secret-token");

  expect(await screen.findByRole("heading", { name: "Join G2T" })).toBeVisible();
  expect(screen.getByText("You will join as a developer.")).toBeVisible();
  expect(screen.getByLabelText("Work email")).toHaveAttribute("readonly");
  await type("Your name", "Sana");
  await type("Password", PASSWORD);
  await press("Join the team");

  expect(await screen.findByRole("heading", { name: "Projects" })).toBeVisible();
  expect(join).toHaveBeenCalledWith({
    body: { token: "secret-token", name: "Sana", password: PASSWORD },
  });
});

test("says so when an invite no longer works", async () => {
  vi.mocked(openInvite).mockResolvedValue({
    error: { detail: "This invite does not work any more." },
  } as never);
  open("/join#old");

  expect(await screen.findByRole("alert")).toHaveTextContent("This invite does not work any more.");
});

test("signs out", async () => {
  vi.mocked(getMe).mockResolvedValue({ data: MANAGER } as never);
  vi.mocked(signOut).mockResolvedValue({ data: {} } as never);
  open("/team");
  await screen.findByRole("heading", { name: "People in G2T" });
  await press("Sign out");

  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("says so when signing out did not work", async () => {
  vi.mocked(getMe).mockResolvedValue({ data: MANAGER } as never);
  vi.mocked(signOut).mockResolvedValue({ error: {} } as never);
  open("/");
  await screen.findByRole("heading", { name: "Projects" });
  await press("Sign out");

  expect(await screen.findByRole("alert")).toHaveTextContent("You are still signed in.");
});

test("asks to sign in again when the session ends", async () => {
  vi.mocked(getMe).mockResolvedValue({ data: MANAGER } as never);
  open("/");
  await screen.findByRole("heading", { name: "Projects" });

  window.dispatchEvent(new Event("signed-out"));

  expect(await screen.findByRole("heading", { name: "Sign in" })).toBeVisible();
});

test("an API that is down is not the same as signed out", async () => {
  vi.mocked(getMe).mockResolvedValue({ error: "", response: { status: 502 } } as never);
  open("/");

  expect(await screen.findByRole("alert", {}, { timeout: 3000 })).toHaveTextContent(
    "PlanSense cannot be reached.",
  );
});

test("a developer cannot start a project", async () => {
  vi.mocked(getMe).mockResolvedValue({ data: DEVELOPER } as never);
  open("/");
  expect(await screen.findByText(/There are no projects yet/)).toBeVisible();
  expect(screen.queryByRole("link", { name: "New project" })).not.toBeInTheDocument();
});

test("a developer who types the address of a manager page is told why not", async () => {
  vi.mocked(getMe).mockResolvedValue({ data: DEVELOPER } as never);
  open("/new");

  expect(await screen.findByRole("alert")).toHaveTextContent("Only a manager can open this page.");
});
