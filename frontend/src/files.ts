const MAX_MB = 20;

/** Check the easy things before the upload. The API checks everything again. */
export function findFileProblem(file: File): string | null {
  const name = file.name.toLowerCase();
  if (name.endsWith(".doc"))
    return "This is an old Word file. Open it in Word and save it as .docx.";
  if (!name.endsWith(".pdf") && !name.endsWith(".docx"))
    return "Choose a PDF or a Word file (.docx).";
  if (file.size > MAX_MB * 1024 * 1024) return `This file is too big. The limit is ${MAX_MB} MB.`;
  return null;
}

export function formatSize(bytes: number): string {
  const megabytes = bytes / 1024 / 1024;
  return megabytes >= 1
    ? `${megabytes.toFixed(1)} MB`
    : `${Math.max(1, Math.round(bytes / 1024))} KB`;
}
