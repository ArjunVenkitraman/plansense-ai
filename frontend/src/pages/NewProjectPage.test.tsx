import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { createProject, listProjects } from "../api/generated";
import { App } from "../App";

const SAVED = {
  id: "1",
  name: "Vagai",
  start_date: "2027-01-01",
  deadline: "2027-01-22",
  document: { id: "2", filename: "Vagai_SRS.pdf", status: "uploaded" },
};

// jsdom cannot send a real file, so these tests replace the generated API functions.
vi.mock("../api/generated", () => ({ createProject: vi.fn(), listProjects: vi.fn() }));

function apiAnswers(answer: object) {
  vi.mocked(createProject).mockResolvedValue(answer as never);
}

beforeEach(() => {
  vi.mocked(listProjects).mockResolvedValue({ data: [SAVED] } as never);
  apiAnswers({ data: SAVED });
});
afterEach(() => vi.clearAllMocks());

function renderPage() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={["/new"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const saveButton = () => screen.getByRole("button", { name: "Save the project" });
const chooseFile = () =>
  userEvent.upload(
    screen.getByLabelText("Requirements document"),
    new File(["%PDF-"], "Vagai_SRS.pdf", { type: "application/pdf" }),
  );
function chooseDates(start: string, end: string) {
  fireEvent.change(screen.getByLabelText("Start date"), { target: { value: start } });
  fireEvent.change(screen.getByLabelText("Date promised to the client"), {
    target: { value: end },
  });
}

test("saves the project and shows it in the list", async () => {
  renderPage();
  expect(saveButton()).toBeDisabled();

  await chooseFile();
  chooseDates("2027-01-01", "2027-01-22");
  expect(screen.getByLabelText("Project name")).toHaveValue("Vagai");
  expect(screen.getByText("That gives your team 16 work days.")).toBeVisible();
  await userEvent.click(saveButton());

  expect(await screen.findByRole("heading", { name: "Vagai" })).toBeVisible();
  expect(screen.getByText("Document saved")).toBeVisible();
  expect(screen.getByText("Client date 22 Jan 2027")).toBeVisible();
  expect(createProject).toHaveBeenCalledExactlyOnceWith({
    body: {
      name: "Vagai",
      start_date: "2027-01-01",
      deadline: "2027-01-22",
      file: expect.objectContaining({ name: "Vagai_SRS.pdf" }),
    },
  });
});

test("does not accept a client date before the start date", async () => {
  renderPage();
  await chooseFile();
  chooseDates("2027-01-22", "2027-01-01");

  expect(screen.getByText("The client date must be after the start date.")).toBeVisible();
  expect(saveButton()).toBeDisabled();
});

test("shows the reason when the API rejects the file, and keeps the form", async () => {
  apiAnswers({ error: { detail: "This file is empty." } });
  renderPage();
  await chooseFile();
  chooseDates("2027-01-01", "2027-01-22");
  await userEvent.click(saveButton());

  expect(await screen.findByRole("alert")).toHaveTextContent("This file is empty.");
  expect(screen.getByLabelText("Project name")).toHaveValue("Vagai");

  await userEvent.click(screen.getByRole("button", { name: "Remove" }));
  expect(screen.queryByRole("alert")).not.toBeInTheDocument();
});

test("says so when the API cannot be reached", async () => {
  apiAnswers({ error: "" });
  renderPage();
  await chooseFile();
  chooseDates("2027-01-01", "2027-01-22");
  await userEvent.click(saveButton());

  expect(await screen.findByRole("alert")).toHaveTextContent("The project could not be saved.");
});
