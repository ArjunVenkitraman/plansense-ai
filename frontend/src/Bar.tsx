import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Link, NavLink, Outlet, useNavigate } from "react-router";
import { sendSignOut } from "./api/auth";
import type { Me } from "./api/generated";
import { ROLES } from "./api/team";
import { Logo } from "./icons";
import { setMe, useMe } from "./me";

/** The bar at the top, with the page below it. */
export function BarLayout() {
  const { data: me } = useMe();
  return (
    <>
      <header className="bar glass">
        <Link className="brand" to="/">
          <Logo />
          <span>PlanSense</span>
        </Link>
        {me && <Account me={me} />}
      </header>
      <Outlet />
    </>
  );
}

function Account({ me }: { me: Me }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const signOut = useMutation({
    mutationFn: sendSignOut,
    onSuccess: async () => {
      await navigate("/"); // so the next person does not land on this person's page
      setMe(queryClient, null);
    },
  });

  return (
    <>
      <nav>
        <NavLink to="/" end>
          Projects
        </NavLink>
        <NavLink to="/team">Team</NavLink>
      </nav>
      <div className="me">
        <span className="face" aria-hidden="true">
          {me.name.slice(0, 1).toUpperCase()}
        </span>
        <span className="who">
          <b>{me.name}</b>
          <small>{ROLES[me.role]}</small>
        </span>
        <button className="link" onClick={() => signOut.mutate()} disabled={signOut.isPending}>
          Sign out
        </button>
        {signOut.error && (
          <span className="latec" role="alert">
            You are still signed in. Try again.
          </span>
        )}
      </div>
    </>
  );
}
