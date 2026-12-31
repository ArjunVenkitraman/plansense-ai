import { useQuery, useQueryClient } from "@tanstack/react-query";
import type { QueryClient } from "@tanstack/react-query";
import { useEffect } from "react";
import { fetchMe } from "./api/auth";
import type { Me } from "./api/generated";

const ME = ["me"];
// Pages that work without signing in use these. Everything else is private to one person.
const PUBLIC: unknown[] = ["me", "readiness", "invite"];

/** Who is signed in: undefined while loading, null for nobody. */
export function useMe() {
  return useQuery({ queryKey: ME, queryFn: fetchMe, staleTime: 60_000, retry: 1 });
}

/** Somebody signed in or out. Forget everything that the person before could see. */
export function setMe(queryClient: QueryClient, me: Me | null) {
  queryClient.setQueryData(ME, me);
  queryClient.removeQueries({ predicate: (query) => !PUBLIC.includes(query.queryKey[0]) });
}

/** The API said that the session has ended. The page then asks the person to sign in again. */
export function useSignedOut() {
  const queryClient = useQueryClient();
  useEffect(() => {
    const forget = () => setMe(queryClient, null);
    window.addEventListener("signed-out", forget);
    return () => window.removeEventListener("signed-out", forget);
  }, [queryClient]);
}
