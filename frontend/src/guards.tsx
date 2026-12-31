/* Which pages a person can open. This is only for comfort: the API checks every request itself. */
import { Navigate, Outlet, useLocation } from "react-router";
import type { Location } from "react-router";
import { useMe } from "./me";

/** Sign in first, then come back to the page you wanted. */
export function RequireSignIn() {
  const { data: me, error } = useMe();
  const location = useLocation();

  if (me) return <Outlet />;
  if (me === null) return <Navigate to="/sign-in" replace state={{ from: location }} />;
  return (
    <main>
      {error ? (
        <section className="pane glass" role="alert">
          {error.message}
        </section>
      ) : (
        <p>Loading…</p>
      )}
    </main>
  );
}

export function RequireManager() {
  const { data: me } = useMe();
  if (me?.role === "manager") return <Outlet />;
  return (
    <main>
      <section className="pane glass" role="alert">
        Only a manager can open this page.
      </section>
    </main>
  );
}

/** Signing in changes who "me" is, and this then opens the page the person wanted. */
export function OnlySignedOut() {
  const { data: me } = useMe();
  const state = useLocation().state as { from?: Location } | null;
  if (me) return <Navigate to={state?.from ?? "/"} replace />;
  return <Outlet />;
}
