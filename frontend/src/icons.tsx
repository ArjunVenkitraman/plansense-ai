import type { ReactNode } from "react";

function Icon({ children }: { children: ReactNode }) {
  return (
    <svg className="i" viewBox="0 0 16 16" aria-hidden="true">
      {children}
    </svg>
  );
}

export const UploadIcon = () => (
  <Icon>
    <path d="M8 10.5V2.8M5 5.5l3-3 3 3M2.8 10v3.2h10.4V10" />
  </Icon>
);

export const DocumentIcon = () => (
  <Icon>
    <path d="M4 1.8h5l3 3v9.4H4zM9 1.8v3h3M6 8.3h4M6 10.8h4" />
  </Icon>
);

export const ChevronIcon = () => (
  <Icon>
    <path d="M6 3.5 10.5 8 6 12.5" />
  </Icon>
);

export const PlusIcon = () => (
  <Icon>
    <path d="M8 3v10M3 8h10" />
  </Icon>
);

export const CheckIcon = () => (
  <Icon>
    <path d="M3.5 8.5 6.5 11.5 12.5 5" />
  </Icon>
);

export const EyeIcon = () => (
  <Icon>
    <path d="M1.5 8S4 3.5 8 3.5 14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8Z" />
    <circle cx="8" cy="8" r="2" />
  </Icon>
);

export const EyeOffIcon = () => (
  <Icon>
    <path d="M1.5 8S4 3.5 8 3.5 14.5 8 14.5 8 12 12.5 8 12.5 1.5 8 1.5 8ZM2.5 13.5l11-11" />
  </Icon>
);

export const Logo = () => (
  <svg className="mark" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
    <rect x="1" y="6" width="6" height="12" rx="2" />
    <rect x="9" y="6" width="6" height="12" rx="2" opacity=".45" />
    <rect x="18" y="2" width="2.6" height="20" rx="1.3" />
  </svg>
);
