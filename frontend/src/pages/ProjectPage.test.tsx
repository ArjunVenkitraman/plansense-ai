import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { getMe, getProject, listSections, replaceDocument } from "../api/generated";
import type { DocumentSummary } from "../api/generated";
import { App } from "../App";
import { DEVELOPER, MANAGER } from "../test-people";

vi.mock("../api/generated");

function projectWith(document: Partial<DocumentSummary>) {
  return {
    data: {
      id: "1",
      name: "Vagai",
      start_date: "2027-01-01",
      deadline: "2027-01-22",
      document: { id: "2", filename: "srs.pdf", error: null, picture_pages: [], ...document },
    },
  } as never;
}

const SECTIONS = [
  { id: "a", heading_path: [], page_start: 1, page_end: 1, text: "Title page" },
  {
    id: "b",
    heading_path: ["3 During the meeting", "3.4 Topic timer"],
    page_start: 11,
    page_end: 12,
    text: "The moderator shall warn the group.",
  },
];

beforeEach(() => {
  vi.mocked(getMe).mockResolvedValue({ data: MANAGER } as never);
});
afterEach(() => vi.clearAllMocks());

function renderPage() {
  render(
    <QueryClientProvider
      client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}
    >
      <MemoryRouter initialEntries={["/projects/1"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test("waits for the worker, then shows the sections with their pages", async () => {
  vi.mocked(getProject)
    .mockResolvedValueOnce(projectWith({ status: "parsing" }))
    .mockResolvedValue(projectWith({ status: "parsed" }));
  vi.mocked(listSections).mockResolvedValue({ data: SECTIONS } as never);
  renderPage();

  expect(await screen.findByText("Reading the document")).toBeVisible();
  expect(screen.queryByText("Replace file")).not.toBeInTheDocument();

  expect(
    await screen.findByText("What PlanSense read: 2 sections", {}, { timeout: 3000 }),
  ).toBeVisible();
  expect(screen.getByText("Before the first heading")).toBeVisible();
  expect(screen.getByRole("heading", { name: "3 During the meeting" })).toBeVisible();
  expect(screen.getByText("Pages 11 to 12")).toBeVisible();
  const sentence = screen.getByText("The moderator shall warn the group.");
  expect(sentence).not.toBeVisible();
  await userEvent.click(screen.getByText("3.4 Topic timer"));
  expect(sentence).toBeVisible();
});

test("shows why a file could not be read, and lets the person replace it", async () => {
  vi.mocked(getProject).mockResolvedValue(
    projectWith({ status: "failed", error: "This file is a scan." }),
  );
  vi.mocked(replaceDocument).mockResolvedValue({ data: {} } as never);
  renderPage();

  expect(await screen.findByRole("alert")).toHaveTextContent("This file is a scan.");
  const file = new File(["%PDF-"], "better.pdf");
  await userEvent.upload(screen.getByLabelText("Replace file"), file);

  await waitFor(() =>
    expect(replaceDocument).toHaveBeenCalledWith({ path: { project_id: "1" }, body: { file } }),
  );
});

test("names the pages that were only pictures", async () => {
  vi.mocked(getProject).mockResolvedValue(projectWith({ status: "parsed", picture_pages: [4, 7] }));
  vi.mocked(listSections).mockResolvedValue({ data: SECTIONS } as never);
  renderPage();

  expect(await screen.findByText(/Pages: 4, 7\./)).toBeVisible();
});

test("says so when the project does not exist", async () => {
  vi.mocked(getProject).mockResolvedValue({
    error: { detail: "This project does not exist." },
  } as never);
  renderPage();

  expect(await screen.findByRole("alert")).toHaveTextContent("This project does not exist.");
});

test("a developer can read the document but not replace it", async () => {
  vi.mocked(getMe).mockResolvedValue({ data: DEVELOPER } as never);
  vi.mocked(getProject).mockResolvedValue(projectWith({ status: "parsed" }));
  vi.mocked(listSections).mockResolvedValue({ data: SECTIONS } as never);
  renderPage();

  expect(await screen.findByText("3.4 Topic timer")).toBeVisible();
  expect(screen.queryByText("Replace file")).not.toBeInTheDocument();
});
