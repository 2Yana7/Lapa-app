import assert from "node:assert/strict";
import test from "node:test";
import { petDiarySummary } from "../lib/pet-diary-summary.ts";
test("today includes completed and planned entries, not yesterday or future events", () => {
  const now = new Date(2026, 10, 23, 12);
  const date = (day, hour) => new Date(2026, 10, day, hour).toISOString();
  assert.deepEqual(petDiarySummary([
    { occurred_at: date(23, 8) }, { occurred_at: date(22, 8) },
  ], [{ due_at: date(23, 20) }, { due_at: date(24, 8) }, { due_at: date(22, 8) }], now),
  { events: 2, reminders: 3 });
  assert.deepEqual(petDiarySummary([], [], now), { events: 0, reminders: 0 });
});
