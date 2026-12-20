import assert from "node:assert/strict";
import test from "node:test";
import { extractErrorMessage } from "../lib/api-errors.ts";
test("failed GET with an unreadable response does not request form fields", () => {
  assert.equal(extractErrorMessage({}, 400, "GET"), "Не удалось загрузить данные. Попробуйте ещё раз.");
});
test("server failure cannot be confused with invalid user input", () => {
  assert.match(extractErrorMessage({}, 500, "GET"), /Ошибка сервера/);
  assert.match(extractErrorMessage({detail:"Traceback secret"}, 500), /Ошибка сервера/);
});
test("validation errors remain useful for actual forms", () => {
  assert.equal(extractErrorMessage({email:["Неверная почта"]},400), "Неверная почта");
  assert.equal(extractErrorMessage({detail:"Неверный код"},400), "Неверный код");
});
test("rate limit and non JSON failures have meaningful messages", () => {
  assert.match(extractErrorMessage({},429,"GET"), /Слишком много/);
  assert.match(extractErrorMessage(null,502,"GET"), /Ошибка сервера/);
});
