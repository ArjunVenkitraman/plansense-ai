import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import type { DocumentSummary, ProjectSummary } from "../api/generated";
import { fetchProjects, projectKeys } from "../api/projects";
import { formatDate } from "../dates";
import { DocumentIcon, PlusIcon, UploadIcon } from "../icons";
import { useMe } from "../me";

const DOCUMENT_STATUS: Record<DocumentSummary["status"], string> = {
  uploaded: "Waiting to be read",
  parsing: "Reading the document",
  parsed: "Document read",
  failed: "Document could not be read",
};

const PILL: Record<DocumentSummary["status"], string> = {
  uploaded: "",
  parsing: "",
  parsed: "ok",
  failed: "late",
};

export function ProjectsPage() {
  const isManager = useMe().data?.role === "manager";
  const { data: projects, isPending } = useQuery({
    queryKey: projectKeys.all,
    queryFn: fetchProjects,
  });

  return (
    <main className="wide">
      <div className="title">
        <h1>Projects</h1>
        {isManager && (
          <Link className="btn pri" to="/new">
            <PlusIcon />
            New project
          </Link>
        )}
      </div>
      {isPending && <p>Loading your projects…</p>}
      {!isPending && !projects && (
        <section className="pane glass" role="alert">
          The projects could not be loaded. Check that the app is running, then refresh the page.
        </section>
      )}
      {projects?.length === 0 && !isManager && (
        <section className="pane glass">
          There are no projects yet. Your manager can add the first one.
        </section>
      )}
      {projects && (
        <ul className="cards">
          {projects.map((project) => (
            <li key={project.id}>
              <ProjectCard project={project} />
            </li>
          ))}
          {isManager && (
            <li>
              <Link className="pcard ghost" to="/new">
                <span className="up">
                  <UploadIcon />
                </span>
                <b>Start from a document</b>
                <span className="d">Upload what the client wants, and the date you promised.</span>
              </Link>
            </li>
          )}
        </ul>
      )}
    </main>
  );
}

function ProjectCard({ project }: { project: ProjectSummary }) {
  const { document } = project;
  return (
    <Link className="pcard glass" to={`/projects/${project.id}`}>
      {document && (
        <span className={`pill ${PILL[document.status]}`}>{DOCUMENT_STATUS[document.status]}</span>
      )}
      <h2>{project.name}</h2>
      {document && (
        <p className="d file">
          <DocumentIcon />
          <span>{document.filename}</span>
        </p>
      )}
      <p className="ft">
        <span>Starts {formatDate(project.start_date)}</span>
        <span>Client date {formatDate(project.deadline)}</span>
      </p>
    </Link>
  );
}
