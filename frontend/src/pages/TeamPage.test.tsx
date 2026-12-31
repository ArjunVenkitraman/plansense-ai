import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { cancelInvite, createInvite, getMe, listInvites, listMembers } from "../api/generated";
import { App } from "../App";
import { DEVELOPER, MANAGER } from "../test-people";

vi.mock("../api/generated");

const LINK = "http://localhost:5173/join#secret";
const PENDING = {
  id: "i",
  email: "ruth@example.com",
  role: "tester",
  expires_at: "2027-01-07T10:00:00Z",
};

beforeEach(() => {
  vi.mocked(getMe).mockResolvedValue({ data: MANAGER } as never);
  vi.mocked(listMembers).mockResolvedValue({ data: [MANAGER, DEVELOPER] } as never);
  vi.mocked(listInvites).mockResolvedValue({ data: [] } as never);
  vi.mocked(createInvite).mockResolvedValue({ data: { link: LINK } } as never);
  vi.mocked(cancelInvite).mockResolvedValue({ data: {} } as never);
});
afterEach(() => vi.resetAllMocks());

function renderPage() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={["/team"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test("a manager invites a tester and copies the link", async () => {
  const user = userEvent.setup(); // also gives the test a clipboard
  renderPage();
  await user.type(await screen.findByLabelText("Email"), "ruth@example.com");
  await user.selectOptions(screen.getByLabelText("Role"), "Tester");
  vi.mocked(listInvites).mockResolvedValue({ data: [PENDING] } as never);
  await user.click(screen.getByRole("button", { name: "Make a link" }));

  expect(await screen.findByLabelText("Link for ruth@example.com")).toHaveValue(LINK);
  expect(createInvite).toHaveBeenCalledWith({
    body: { email: "ruth@example.com", role: "tester" },
  });
  await user.click(screen.getByRole("button", { name: "Copy link" }));
  expect(await screen.findByRole("button", { name: "Copied" })).toBeVisible();
  expect(await navigator.clipboard.readText()).toBe(LINK);
  expect(await screen.findByText("Tester, until 7 Jan 2027")).toBeVisible();

  vi.mocked(listInvites).mockResolvedValue({ data: [] } as never);
  await user.click(screen.getByRole("button", { name: "Cancel the invite for ruth@example.com" }));
  await vi.waitFor(() => expect(screen.queryByText("Waiting to join")).not.toBeInTheDocument());
  expect(screen.queryByLabelText("Link for ruth@example.com")).not.toBeInTheDocument();
});

test("a developer sees the team but no invites", async () => {
  vi.mocked(getMe).mockResolvedValue({ data: DEVELOPER } as never);
  renderPage();

  expect(await screen.findByText("sana@example.com")).toBeVisible();
  expect(screen.queryByText("Invite someone")).not.toBeInTheDocument();
  expect(listInvites).not.toHaveBeenCalled();
});
