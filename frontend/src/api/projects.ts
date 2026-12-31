import { createProject, listProjects } from "./generated";
import type { BodyCreateProject } from "./generated";
import "./setup";

export const projectsKey = ["projects"];

export async function fetchProjects() {
  const { data } = await listProjects();
  if (!data) throw new Error("The projects could not be loaded.");
  return data;
}

export async function saveProject(project: BodyCreateProject) {
  const { data, error } = await createProject({ body: project });
  if (data) return data;
  // The API writes these messages for people, so show them as they are.
  if (error && typeof error.detail === "string") throw new Error(error.detail);
  throw new Error("The project could not be saved. Please try again.");
}
