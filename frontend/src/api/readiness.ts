import { getReadiness } from "./generated";
import "./setup";

export async function fetchReadiness() {
  const { data, error } = await getReadiness();
  // A 503 still carries the list of stores, so it is an answer and not a failure.
  const readiness = data ?? error;
  if (!readiness || !("postgres" in readiness)) throw new Error("The API is not answering.");
  return readiness;
}
