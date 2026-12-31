/** The API writes its messages for people, so show them as they are. */
export function toError(error: unknown, fallback: string) {
  const detail = typeof error === "object" && error && "detail" in error ? error.detail : undefined;
  return new Error(typeof detail === "string" ? detail : fallback);
}
