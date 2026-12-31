import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import type { ChangeEvent } from "react";
import { useParams } from "react-router";
import type { DocumentSection, DocumentSummary } from "../api/generated";
import { fetchProject, fetchSections, projectKeys, saveNewDocument } from "../api/projects";
import { formatDate } from "../dates";
import { findFileProblem } from "../files";
import { ChevronIcon, DocumentIcon } from "../icons";
import { useMe } from "../me";

const isWaiting = (document?: DocumentSummary | null) =>
  document?.status === "uploaded" || document?.status === "parsing";

export function ProjectPage() {
  const { projectId = "" } = useParams();
  const { data: project, error } = useQuery({
    queryKey: projectKeys.one(projectId),
    queryFn: () => fetchProject(projectId),
    // Ask again every second, but only while the worker is reading.
    refetchInterval: (query) => (isWaiting(query.state.data?.document) ? 1000 : false),
  });

  if (!project)
    return (
      <main>
        {error ? (
          <section className="pane glass" role="alert">
            {error.message}
          </section>
        ) : (
          <p>Loading the project…</p>
        )}
      </main>
    );

  const { document } = project;
  return (
    <main>
      <div className="title">
        <div>
          <h1>{project.name}</h1>
          <p className="dim">
            Starts {formatDate(project.start_date)}. Client date {formatDate(project.deadline)}.
          </p>
        </div>
      </div>
      {document && (
        <>
          <DocumentPane key={document.id} projectId={project.id} document={document} />
          {document.status === "parsed" && <Sections document={document} />}
        </>
      )}
    </main>
  );
}

function DocumentPane({ projectId, document }: { projectId: string; document: DocumentSummary }) {
  const queryClient = useQueryClient();
  const isManager = useMe().data?.role === "manager";
  const replace = useMutation({
    mutationFn: async (file: File) => {
      const problem = findFileProblem(file);
      if (problem) throw new Error(problem);
      return saveNewDocument(projectId, file);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: projectKeys.all }),
  });

  function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // so that choosing the same file again works
    if (file) replace.mutate(file);
  }

  return (
    <section className="pane glass">
      <div className="docrow">
        <DocumentIcon />
        <div>
          <b>{document.filename}</b>
          <small role="status">
            {document.status === "uploaded" && "Waiting to be read"}
            {document.status === "parsing" && "Reading the document"}
            {document.status === "parsed" && "Document read"}
            {document.status === "failed" && "Document could not be read"}
          </small>
        </div>
        {isManager && !isWaiting(document) && (
          <label className="btn">
            {replace.isPending ? "Saving…" : "Replace file"}
            <input
              className="hidden-input"
              type="file"
              accept=".pdf,.docx"
              onChange={chooseFile}
              disabled={replace.isPending}
            />
          </label>
        )}
      </div>
      {isWaiting(document) && <div className="meter" aria-hidden="true" />}
      {document.error && (
        <p className="problem" role="alert">
          {document.error}
        </p>
      )}
      {document.picture_pages.length > 0 && (
        <p className="problem">
          Some pages are only pictures, so their text was not read. Pages:{" "}
          {document.picture_pages.join(", ")}.
        </p>
      )}
      {replace.error && (
        <p className="problem" role="alert">
          {replace.error.message}
        </p>
      )}
    </section>
  );
}

function Sections({ document }: { document: DocumentSummary }) {
  const { data: sections, error } = useQuery({
    queryKey: projectKeys.sections(document.id),
    queryFn: () => fetchSections(document.id),
    staleTime: Infinity, // a document that has been read never changes
  });

  if (error)
    return (
      <section className="pane glass" role="alert">
        {error.message}
      </section>
    );
  if (!sections) return <p>Loading the sections…</p>;

  return (
    <section className="pane glass">
      <h2>
        What PlanSense read: {sections.length} {sections.length === 1 ? "section" : "sections"}
      </h2>
      <p className="dim">Open a section to compare it with your document.</p>
      <div className="sections">
        {groupByPart(sections).map(({ title, items }) => (
          <div key={items[0]?.id} className="part">
            {title && <h3>{title}</h3>}
            {items.map((section) => (
              <SectionRow key={section.id} section={section} />
            ))}
          </div>
        ))}
      </div>
    </section>
  );
}

function SectionRow({ section }: { section: DocumentSection }) {
  const [part, ...path] = section.heading_path;
  return (
    <details>
      <summary>
        <ChevronIcon />
        <span>
          {path.at(-1) ?? (part ? "Introduction to this part" : "Before the first heading")}
        </span>
        <small>{formatPages(section)}</small>
      </summary>
      {path.length > 1 && <small>In {path.slice(0, -1).join(", ")}</small>}
      <p>{section.text}</p>
    </details>
  );
}

/** Put sections that share their first heading together, and keep the order of the document. */
function groupByPart(sections: DocumentSection[]) {
  const groups: { title: string | undefined; items: DocumentSection[] }[] = [];
  for (const section of sections) {
    const title = section.heading_path[0];
    const last = groups.at(-1);
    if (last && last.title === title) last.items.push(section);
    else groups.push({ title, items: [section] });
  }
  return groups;
}

function formatPages({ page_start, page_end }: DocumentSection) {
  if (page_start === null || page_end === null) return ""; // Word files have no fixed pages
  return page_start === page_end ? `Page ${page_start}` : `Pages ${page_start} to ${page_end}`;
}
