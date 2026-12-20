export type DayStatusInput = { status: "done" | "planned" | "automatic"; overdue?: boolean };

export function countDayStatuses(marks: readonly DayStatusInput[]) {
  const counts = { done: 0, planned: 0, overdue: 0 };
  for (const mark of marks) {
    if (mark.status === "done") counts.done += 1;
    else if (mark.overdue) counts.overdue += 1;
    else counts.planned += 1;
  }
  return counts;
}
