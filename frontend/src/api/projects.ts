import {
  createProject,
  getProject,
  listProjects,
  listSections,
  replaceDocument,
} from "./generated";
import type { BodyCreateProject } from "./generated";
import "./setup";

export const projectKeys = {
  all: ["projects"],
  one: (id: string) => ["projects", id],
  sections: (documentId: string) => ["sections", documentId],
};

/** The API writes its messages for people, so show them as they are. */
function toError(error: unknown, fallback: string) {
  const detail = typeof error === "object" && error && "detail" in error ? error.detail : undefined;
  return new Error(typeof detail === "string" ? detail : fallback);
}

export async function fetchProjects() {
  const { data, error } = await listProjects();
  if (!data) throw toError(error, "The projects could not be loaded.");
  return data;
}

export async function fetchProject(id: string) {
  const { data, error } = await getProject({ path: { project_id: id } });
  if (!data) throw toError(error, "The project could not be loaded.");
  return data;
}

export async function saveProject(project: BodyCreateProject) {
  const { data, error } = await createProject({ body: project });
  if (!data) throw toError(error, "The project could not be saved. Please try again.");
  return data;
}

export async function saveNewDocument(projectId: string, file: File) {
  const { data, error } = await replaceDocument({
    path: { project_id: projectId },
    body: { file },
  });
  if (!data) throw toError(error, "The file could not be saved. Please try again.");
  return data;
}

export async function fetchSections(documentId: string) {
  const { data, error } = await listSections({ path: { document_id: documentId } });
  if (!data) throw toError(error, "The sections could not be loaded.");
  return data;
}
