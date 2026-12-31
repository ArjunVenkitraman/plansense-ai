import { useQuery } from "@tanstack/react-query";
import { fetchReadiness } from "../api/readiness";

const STORES = [
  ["postgres", "PostgreSQL"],
  ["redis", "Redis"],
  ["qdrant", "Qdrant"],
] as const;

export function StatusPage() {
  return (
    <main>
      <div className="title">
        <h1>System status</h1>
      </div>
      <SystemStatus />
    </main>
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
