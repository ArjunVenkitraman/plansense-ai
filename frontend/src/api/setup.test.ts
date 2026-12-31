import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { fetchSignedIn } from "./setup";

const PROJECTS = "http://localhost/api/v1/projects";
const SIGN_IN = "http://localhost/api/v1/auth/sign-in";
const signedOut = vi.fn();

/** An API whose access token has ended. Renewing answers with the given status. */
function apiWithOldToken(renewStatus: number) {
  let renewed = false;
  const fetch = vi.fn(async (input: Request | string) => {
    await Promise.resolve();
    if (typeof input === "string") {
      renewed = renewStatus === 204;
      return new Response(null, { status: renewStatus });
    }
    if (!renewed) return new Response(null, { status: 401 });
    return new Response(await input.text());
  });
  vi.stubGlobal("fetch", fetch);
  return fetch;
}

beforeEach(() => window.addEventListener("signed-out", signedOut));
afterEach(() => {
  window.removeEventListener("signed-out", signedOut);
  vi.unstubAllGlobals();
  vi.clearAllMocks();
});

test("renews an ended token and sends the same request again", async () => {
  apiWithOldToken(204);

  const response = await fetchSignedIn(PROJECTS, { method: "POST", body: "the same body" });

  expect(await response.text()).toBe("the same body");
  expect(signedOut).not.toHaveBeenCalled();
});

test("requests at the same moment renew only once", async () => {
  const fetch = apiWithOldToken(204);

  const responses = await Promise.all([fetchSignedIn(PROJECTS), fetchSignedIn(PROJECTS)]);

  expect(responses.map((response) => response.status)).toEqual([200, 200]);
  expect(fetch.mock.calls.filter(([input]) => typeof input === "string")).toHaveLength(1);
});

test("says so when the session has ended", async () => {
  apiWithOldToken(401);

  expect((await fetchSignedIn(PROJECTS)).status).toBe(401);
  expect(signedOut).toHaveBeenCalledOnce();
});

test("an API that is down does not sign anybody out", async () => {
  apiWithOldToken(502);

  expect((await fetchSignedIn(PROJECTS)).status).toBe(502);
  expect(signedOut).not.toHaveBeenCalled();
});

test("a wrong password is not a reason to renew", async () => {
  const fetch = apiWithOldToken(204);

  expect((await fetchSignedIn(SIGN_IN, { method: "POST" })).status).toBe(401);
  expect(fetch).toHaveBeenCalledOnce();
});
