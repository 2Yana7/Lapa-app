import assert from "node:assert/strict";
import test from "node:test";
import { foodsForRation, nextFeedingTime, sortFeedingTimes } from "../lib/feeding-options.ts";

test("base ration contains only favorited complete food of the selected species", () => {
  const foods = [
    { id: 1, is_favorite: true, target_species: "cat", feeding_purpose: "complete" },
    { id: 2, is_favorite: false, target_species: "cat", feeding_purpose: "complete" },
    { id: 3, is_favorite: true, target_species: "dog", feeding_purpose: "complete" },
    { id: 4, is_favorite: true, target_species: "cat", feeding_purpose: "treat" },
    { id: 5, is_favorite: true, target_species: "cat", feeding_purpose: "unknown" },
    { id: 6, is_favorite: true, target_species: "cat", feeding_purpose: "complementary" },
  ];
  assert.deepEqual(foodsForRation(foods, "base", "cat").map((food) => food.id), [1]);
  assert.deepEqual(foodsForRation(foods, "treat", "cat").map((food) => food.id), [4, 5, 6]);
});

test("adding noon to breakfast and dinner keeps chronological order without mutating input", () => {
  const times = ["08:00", "20:00"];
  assert.deepEqual(sortFeedingTimes([...times, nextFeedingTime(times)]), ["08:00", "12:00", "20:00"]);
  assert.deepEqual(times, ["08:00", "20:00"]);
  assert.equal(nextFeedingTime(["08:00", "12:00", "20:00"]), "16:00");
  assert.deepEqual(sortFeedingTimes(["20:15", "08:05", "12:30"]), ["08:05", "12:30", "20:15"]);
});

test("recommended meals remain an age baseline independent of an arbitrary schedule", async () => {
  const { recommendedMealCount, initialFeedingTimes } = await import("../lib/feeding-options.ts");
  const now = new Date(2026, 10, 23);
  assert.equal(recommendedMealCount("2026-07-23", now), 4);
  assert.equal(recommendedMealCount("2026-05-23", now), 3);
  assert.equal(recommendedMealCount("2025-11-23", now), 2);
  assert.deepEqual(initialFeedingTimes(3), ["08:00", "14:00", "20:00"]);
  assert.equal(initialFeedingTimes(recommendedMealCount("2026-07-23", now)).length, 4);
});
