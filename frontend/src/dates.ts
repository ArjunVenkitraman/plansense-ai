/* Dates are plain "2027-01-22" text everywhere, as the API sends them.
   They are read as UTC, so a time zone can never move a date to the day before. */

const asUtc = (iso: string) => new Date(`${iso}T00:00:00Z`);

/** Monday to Friday, counting both the first and the last day. */
export function countWorkDays(start: string, end: string): number {
  const last = asUtc(end);
  let count = 0;
  for (const day = asUtc(start); day <= last; day.setUTCDate(day.getUTCDate() + 1)) {
    const weekday = day.getUTCDay();
    if (weekday !== 0 && weekday !== 6) count += 1;
  }
  return count;
}

export function formatDate(iso: string): string {
  return asUtc(iso).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

/** Today on this computer's calendar, not in UTC. */
export function today(): string {
  const now = new Date();
  const month = String(now.getMonth() + 1).padStart(2, "0");
  const day = String(now.getDate()).padStart(2, "0");
  return `${now.getFullYear()}-${month}-${day}`;
}
