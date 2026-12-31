import type { ReactNode } from "react";
import { Outlet } from "react-router";
import { CheckIcon, Logo } from "../../icons";

/** The page around sign in, create account and the password pages. */
export function AuthLayout() {
  return (
    <main className="login">
      <section className="pitch">
        <div className="brand big">
          <Logo />
          <span>PlanSense</span>
        </div>
        <h1>Know if the date will work before you promise it.</h1>
        <div className="story" aria-hidden="true">
          <div className="sheet">
            <i />
            <i />
            <p>The moderator shall warn the group when a topic runs over.</p>
            <i />
            <i />
          </div>
          <div className="glass bit b1">
            <span className="face">S</span>
            <div>
              <b>Topic timer</b>
              <small>4 hours, Sana</small>
            </div>
          </div>
          <div className="glass bit b2">
            <span className="dot ok">
              <CheckIcon />
            </span>
            <div>
              <b>4 work days early</b>
              <small>Client date is safe</small>
            </div>
          </div>
        </div>
      </section>
      <Outlet />
    </main>
  );
}

export function Card({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="glass card">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

export function FormProblem({ error }: { error: Error | null }) {
  return (
    error && (
      <p className="problem" role="alert">
        {error.message}
      </p>
    )
  );
}
