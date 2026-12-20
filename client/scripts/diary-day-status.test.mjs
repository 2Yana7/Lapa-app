import assert from "node:assert/strict";
import test from "node:test";
import { countDayStatuses } from "../lib/diary-day-status.ts";

test("completed event does not hide overdue events on the same day", () => {
  assert.deepEqual(countDayStatuses([
    { status: "done" }, { status: "planned", overdue: true }, { status: "planned", overdue: true },
  ]), { done: 1, planned: 0, overdue: 2 });
});

test("automatic reminders count as unfinished; completed records never count overdue", () => {
  assert.deepEqual(countDayStatuses([
    { status: "automatic", overdue: true }, { status: "automatic" }, { status: "done", overdue: true },
  ]), { done: 1, planned: 1, overdue: 1 });
});

test("dates have independent counters and future plans are not overdue", () => {
  assert.deepEqual(countDayStatuses([{ status: "done" }]), { done: 1, planned: 0, overdue: 0 });
  assert.deepEqual(countDayStatuses([{ status: "planned" }]), { done: 0, planned: 1, overdue: 0 });
  assert.deepEqual(countDayStatuses([]), { done: 0, planned: 0, overdue: 0 });
});
