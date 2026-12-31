import { useId, useState } from "react";
import type { ComponentProps } from "react";
import { EyeIcon, EyeOffIcon } from "./icons";

interface FieldProps extends ComponentProps<"input"> {
  label: string;
  hint?: string;
  problem?: string;
}

/** An input whose label, hint and problem are also read out by a screen reader. */
export function Field({ label, hint, problem, children, ...input }: FieldProps) {
  const id = useId();
  const note = problem ?? hint;
  return (
    <div className="f">
      <label htmlFor={id}>{label}</label>
      <div className="with-button">
        <input
          id={id}
          aria-invalid={problem ? true : undefined}
          aria-describedby={note ? `${id}-note` : undefined}
          {...input}
        />
        {children}
      </div>
      {note && (
        <small id={`${id}-note`} className={problem && "latec"}>
          {note}
        </small>
      )}
    </div>
  );
}

export function PasswordField(props: FieldProps) {
  const [shown, setShown] = useState(false);
  return (
    <Field {...props} type={shown ? "text" : "password"}>
      <button
        type="button"
        className="eye"
        aria-label={shown ? "Hide password" : "Show password"}
        onClick={() => setShown(!shown)}
      >
        {shown ? <EyeOffIcon /> : <EyeIcon />}
      </button>
    </Field>
  );
}
