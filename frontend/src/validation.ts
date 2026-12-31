import { useState } from "react";
import type { FormEvent } from "react";

type Problems = Record<string, string>;

// The API has the same number in app/auth/passwords.py, and checks it again.
export const MIN_PASSWORD = 15;
export const PASSWORD_HINT = `${MIN_PASSWORD} characters or more. A short sentence works well.`;

/** One clear sentence for each field that is empty or wrong. The browser finds the mistakes. */
function findProblems(form: HTMLFormElement): Problems {
  const problems: Problems = {};
  for (const input of form.querySelectorAll<HTMLInputElement>("input[name]")) {
    const label = input.labels?.[0]?.textContent.toLowerCase() ?? "this field";
    if (input.required && !input.value.trim()) problems[input.name] = `Enter ${label}.`;
    else if (input.validity.typeMismatch)
      problems[input.name] = "Enter an email address, such as meera@example.com.";
    else if (input.value.length < input.minLength)
      problems[input.name] = `Use ${input.minLength} characters or more.`;
  }
  return problems;
}

/** Check the fields, put the cursor in the first wrong one, and send only when all are right. */
export function useCheckedForm(send: (values: Record<string, string>) => void) {
  const [problems, setProblems] = useState<Problems>({});

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const found = findProblems(form);
    setProblems(found);
    const [first] = Object.keys(found);
    if (first) form.querySelector<HTMLInputElement>(`[name="${first}"]`)?.focus();
    else send(Object.fromEntries(new FormData(form)) as Record<string, string>);
  }

  return { problems, submit };
}
