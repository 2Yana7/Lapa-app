import assert from "node:assert/strict";
import test from "node:test";
import { intervalText, parseRepeatInput } from "../lib/diary-recurrence.ts";

test("user intervals accept minute precision and combinations", () => {
  for (const [input, rule] of [
    ["30 мин", "minutes:30"], ["1 ч 30 мин", "minutes:90"],
    ["1 день 2 часа 15 минут", "minutes:1575"], ["2 недели", "minutes:20160"],
    ["1год", "years:1"], ["3 месяца", "months:3"],
  ]) assert.equal(parseRepeatInput(input), rule, input);
});

test("intervals reject missing units, negatives, fractions, zero and ambiguous calendar mixtures", () => {
  for (const input of ["", "30", "-1 час", "1.5 часа", "0 мин", "1 месяц 2 дня", "1000000000 дней", "1 час и что-то"])
    assert.equal(parseRepeatInput(input), null, input);
});

test("old rules and compound durations stay readable and can be saved again", () => {
  for (const rule of ["daily", "weekly", "fortnightly", "monthly", "yearly", "minutes:1", "minutes:1575", "hours:2"])
    assert.ok(parseRepeatInput(intervalText(rule)), rule);
  assert.equal(intervalText("minutes:1575"), "1 дн 2 ч 15 мин");
  assert.equal(parseRepeatInput(intervalText("minutes:1575")), "minutes:1575");
});
