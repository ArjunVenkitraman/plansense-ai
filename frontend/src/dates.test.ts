import { expect, test } from "vitest";
import { countWorkDays, formatDate } from "./dates";

test.each([
  ["2027-01-01", "2027-01-22", 16], // the Vagai sample in the design
  ["2027-01-01", "2027-01-01", 1],
  ["2027-01-02", "2027-01-03", 0], // Saturday and Sunday
  ["2027-01-22", "2027-01-01", 0],
])("from %s to %s there are %i work days", (start, end, expected) => {
  expect(countWorkDays(start, end)).toBe(expected);
});

test("shows a date in short words", () => {
  expect(formatDate("2027-01-22")).toBe("22 Jan 2027");
});
