import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import type { ChangeEvent, FormEvent } from "react";
import { useNavigate } from "react-router";
import { projectKeys, saveProject } from "../api/projects";
import sampleUrl from "../assets/vagai-srs-sample.pdf?url";
import { countWorkDays, today } from "../dates";
import { findFileProblem, formatSize } from "../files";
import { DocumentIcon, UploadIcon } from "../icons";

const STEPS = ["Document", "Tasks", "People", "Date check"];

/** "vagai-SRS_v2.pdf" becomes "vagai v2", a first guess for the project name. */
function nameFromFile(filename: string) {
  return filename
    .replace(/\.[^.]+$/, "")
    .replace(/[-_]+/g, " ")
    .replace(/\bsrs\b/i, "")
    .replace(/\s+/g, " ")
    .trim();
}

export function NewProjectPage() {
  const [file, setFile] = useState<File | null>(null);
  const [fileProblem, setFileProblem] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [startDate, setStartDate] = useState(today);
  const [deadline, setDeadline] = useState("");
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const save = useMutation({
    mutationFn: saveProject,
    onSuccess: async (project) => {
      await queryClient.invalidateQueries({ queryKey: projectKeys.all });
      await navigate(`/projects/${project.id}`);
    },
  });
  const sample = useMutation({
    mutationFn: async () => {
      const response = await fetch(sampleUrl);
      if (!response.ok) throw new Error("The sample document could not be opened.");
      return new File([await response.blob()], "Vagai SRS (sample).pdf");
    },
    onSuccess: (document) => {
      setFileProblem(null);
      setFile(document);
      setName((current) => current || "Vagai");
    },
  });

  const hasDates = startDate !== "" && deadline !== "";
  const workDays = hasDates ? countWorkDays(startDate, deadline) : 0;
  const ready = file !== null && name.trim() !== "" && workDays > 0;
  const problem = fileProblem ?? save.error?.message ?? sample.error?.message;

  function chooseFile(event: ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0];
    if (!chosen) return;
    save.reset();
    sample.reset();
    const problem = findFileProblem(chosen);
    setFileProblem(problem);
    event.target.value = ""; // so that choosing the same file again works
    if (problem) return;
    setFile(chosen);
    setName((current) => current || nameFromFile(chosen.name));
  }

  function removeFile() {
    save.reset();
    setFile(null);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!file || !ready || save.isPending) return;
    save.mutate({ name, start_date: startDate, deadline, file });
  }

  return (
    <main>
      <ol className="stepper">
        {STEPS.map((step, index) => (
          <li
            key={step}
            className={index === 0 ? "on" : undefined}
            aria-current={index === 0 ? "step" : undefined}
          >
            <span>{index + 1}</span> {step}
          </li>
        ))}
      </ol>
      <div className="title">
        <h1>What does the client want?</h1>
      </div>
      <form onSubmit={submit}>
        <section className="pane glass form">
          {file ? (
            <div className="drop has">
              <DocumentIcon />
              <div>
                <b>{file.name}</b>
                <small>{formatSize(file.size)}, ready to read</small>
              </div>
              <button type="button" className="link" onClick={removeFile} disabled={save.isPending}>
                Remove
              </button>
            </div>
          ) : (
            <>
              <label className="drop">
                <UploadIcon />
                <b>Drop the requirements document here</b>
                <small>PDF or Word (.docx), up to 20 MB</small>
                <input
                  type="file"
                  aria-label="Requirements document"
                  accept=".pdf,.docx"
                  onChange={chooseFile}
                />
                <span className="btn">Choose a file</span>
              </label>
              <p className="or">
                No file at hand?{" "}
                <button
                  type="button"
                  className="link"
                  onClick={() => sample.mutate()}
                  disabled={sample.isPending}
                >
                  Use the sample document
                </button>
              </p>
            </>
          )}
          <label className="f">
            Project name
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              maxLength={200}
              placeholder="For example, Vagai"
            />
          </label>
          <div className="half">
            <label className="f">
              Start date
              <input
                type="date"
                value={startDate}
                onChange={(event) => setStartDate(event.target.value)}
              />
            </label>
            <label className="f">
              Date promised to the client
              <input
                type="date"
                value={deadline}
                min={startDate}
                onChange={(event) => setDeadline(event.target.value)}
              />
            </label>
          </div>
          <DateMessage hasDates={hasDates} inOrder={startDate <= deadline} workDays={workDays} />
          {problem && (
            <p className="problem" role="alert">
              {problem}
            </p>
          )}
        </section>
        <div className="foot glass">
          <p>{file ? "Reading takes a few seconds." : "Add a document to continue."}</p>
          <button className="btn pri" disabled={!ready || save.isPending}>
            {save.isPending ? "Saving…" : "Read the document"}
          </button>
        </div>
      </form>
    </main>
  );
}

interface DateMessageProps {
  hasDates: boolean;
  inOrder: boolean;
  workDays: number;
}

function DateMessage({ hasDates, inOrder, workDays }: DateMessageProps) {
  if (!hasDates) return <p className="dim">Choose both dates to see the work days between them.</p>;
  if (!inOrder) return <p className="latec">The client date must be after the start date.</p>;
  if (workDays === 0) return <p className="latec">There are no work days between these dates.</p>;
  return (
    <p className="dim">
      That gives your team {workDays} work {workDays === 1 ? "day" : "days"}.
    </p>
  );
}
