import { useQuery } from "@tanstack/react-query";
import { fetchReadiness } from "./api/readiness";
import "./App.css";

const STORES = [
  ["postgres", "PostgreSQL"],
  ["redis", "Redis"],
  ["qdrant", "Qdrant"],
] as const;

export function App() {
  return (
    <>
      <header className="bar glass">
        <div className="brand">
          <Logo />
          <span>PlanSense</span>
        </div>
      </header>
      <main>
        <h1>The project is set up</h1>
        <p>This page checks the parts behind the app. The real screens will replace it.</p>
        <SystemStatus />
      </main>
    </>
  );
}

function SystemStatus() {
  const { data, isPending } = useQuery({
    queryKey: ["readiness"],
    queryFn: fetchReadiness,
    retry: false,
    refetchInterval: 5000,
  });

  if (isPending) return <section className="pane glass">Checking…</section>;
  if (!data)
    return (
      <section className="pane glass" role="alert">
        The API is not answering.
      </section>
    );

  const allWorking = STORES.every(([key]) => data[key] === "ok");
  return (
    <section className="pane glass">
      <h2>{allWorking ? "Everything is running." : "Something is not running."}</h2>
      <ul>
        {STORES.map(([key, name]) => (
          <li key={key}>
            <span>{name}</span>
            {data[key] === "ok" ? (
              <span className="pill ok">Working</span>
            ) : (
              <span className="pill late">Not working</span>
            )}
          </li>
        ))}
      </ul>
    </section>
  );
}

function Logo() {
  return (
    <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <rect x="1" y="6" width="6" height="12" rx="2" />
      <rect x="9" y="6" width="6" height="12" rx="2" opacity=".45" />
      <rect x="18" y="2" width="2.6" height="20" rx="1.3" />
    </svg>
  );
}
