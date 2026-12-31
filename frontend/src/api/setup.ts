import { client } from "./generated/client.gen";

const REFRESH = "/api/v1/auth/refresh";
let renewing: Promise<Response> | null = null;

/** Ask for a new access token. Calls at the same moment share one request. */
function renew() {
  renewing ??= fetch(REFRESH, { method: "POST" }).finally(() => {
    renewing = null;
  });
  return renewing;
}

/** Only "who am I" and the pages behind sign in are worth renewing for, not a wrong password. */
function canRenew(url: string) {
  const { pathname } = new URL(url);
  return pathname === "/api/v1/auth/me" || !pathname.startsWith("/api/v1/auth/");
}

/**
 * The access token lasts 15 minutes. When it ends, renew it and send the same request again, so
 * the person notices nothing. The cookies do the work: this code never sees a token.
 */
export async function fetchSignedIn(input: RequestInfo | URL, init?: RequestInit) {
  const request = new Request(input, init);
  const again = request.clone(); // a request with a file can be sent only once
  const response = await fetch(request);
  if (response.status !== 401 || !canRenew(request.url)) return response;

  const renewed = await renew();
  if (renewed.ok) return fetch(again);
  if (renewed.status === 401) {
    window.dispatchEvent(new Event("signed-out"));
    return response;
  }
  // The API is down. That is not the same as being signed out. Copies, because calls share it.
  return renewed.clone();
}

client.setConfig({ baseUrl: window.location.origin, fetch: fetchSignedIn });
