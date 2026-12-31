import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test, vi } from "vitest";
import { App } from "../App";

function renderApp(answer: () => Promise<Response>) {
  vi.stubGlobal("fetch", vi.fn(answer));
  render(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter initialEntries={["/status"]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const json = (body: object, status: number) => () =>
  Promise.resolve(Response.json(body, { status }));

afterEach(() => vi.unstubAllGlobals());

test("says everything works when all stores answer", async () => {
  renderApp(json({ postgres: "ok", redis: "ok", qdrant: "ok" }, 200));

  expect(await screen.findByText("Everything is running.")).toBeVisible();
  expect(screen.getAllByText("Working")).toHaveLength(3);
});

test("names the store that is down", async () => {
  renderApp(json({ postgres: "ok", redis: "ok", qdrant: "down" }, 503));

  expect(await screen.findByText("Something is not running.")).toBeVisible();
  expect(screen.getByText("Qdrant").closest("li")).toHaveTextContent("Not working");
  expect(screen.getByText("PostgreSQL").closest("li")).toHaveTextContent("Working");
});

test("says so when the API cannot be reached", async () => {
  renderApp(() => Promise.reject(new TypeError("Failed to fetch")));

  expect(await screen.findByRole("alert")).toHaveTextContent("The API is not answering.");
});

test("treats a proxy error as the API not answering", async () => {
  renderApp(() => Promise.resolve(new Response("", { status: 502 })));

  expect(await screen.findByRole("alert")).toHaveTextContent("The API is not answering.");
});
