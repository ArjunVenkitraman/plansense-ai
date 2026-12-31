import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { createProject, getMe, getProject } from "../api/generated";
import { App } from "../App";
import { MANAGER } from "../test-people";

const SAVED = {
  id: "1",
  name: "Vagai",
  start_date: "2027-01-01",
  deadline: "2027-01-22",
  document: {
    id: "2",
    filename: "Vagai_SRS.pdf",
    status: "uploaded",
    error: null,
    picture_pages: [],
  },
};

// jsdom cannot send a real file, so these tests replace the generated API functions.
vi.mock("../api/generated");

function apiAnswers(answer: object) {
  vi.mocked(createProject).mockResolvedValue(answer as never);
}

beforeEach(() => {
  vi.mocked(getMe).mockResolvedValue({ data: MANAGER } as never);
  vi.mocked(getProject).mockResolvedValue({ data: SAVED } as never);
  apiAnswers({ data: SAVED });
});
afterEach(() => vi.clearAllMocks());

async function renderPage() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={["/new"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await screen.findByRole("heading", { name: "What does the client want?" });
}

const saveButton = () => screen.getByRole("button", { name: "Read the document" });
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

test("saves the project and opens it", async () => {
  await renderPage();
  expect(saveButton()).toBeDisabled();

  await chooseFile();
  chooseDates("2027-01-01", "2027-01-22");
  expect(screen.getByLabelText("Project name")).toHaveValue("Vagai");
  expect(screen.getByText("That gives your team 16 work days.")).toBeVisible();
  await userEvent.click(saveButton());

  expect(await screen.findByRole("heading", { name: "Vagai" })).toBeVisible();
  expect(screen.getByText("Waiting to be read")).toBeVisible();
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
  await renderPage();
  await chooseFile();
  chooseDates("2027-01-22", "2027-01-01");

  expect(screen.getByText("The client date must be after the start date.")).toBeVisible();
  expect(saveButton()).toBeDisabled();
});

test("shows the reason when the API rejects the file, and keeps the form", async () => {
  apiAnswers({ error: { detail: "This file is empty." } });
  await renderPage();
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
  await renderPage();
  await chooseFile();
  chooseDates("2027-01-01", "2027-01-22");
  await userEvent.click(saveButton());

  expect(await screen.findByRole("alert")).toHaveTextContent("The project could not be saved.");
});

test("refuses a wrong file before uploading it", async () => {
  await renderPage();
  const input = screen.getByLabelText("Requirements document");
  // A dropped file can have any type, so this skips the file picker's own filter.
  fireEvent.change(input, { target: { files: [new File(["x"], "notes.txt")] } });

  expect(await screen.findByRole("alert")).toHaveTextContent("Choose a PDF or a Word file");
  expect(saveButton()).toBeDisabled();
});
