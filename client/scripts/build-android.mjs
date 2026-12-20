import { spawnSync } from "node:child_process";
import { copyFileSync, existsSync, mkdirSync, readFileSync } from "node:fs";
import path from "node:path";
import os from "node:os";

const env = {
  ...process.env,
  NODE_ENV: "production",
  EXPO_NO_DOTENV: "1",
  EXPO_PUBLIC_API_URL: "https://pets.fufiq.com",
  EXPO_PUBLIC_API_FALLBACK_URL: "https://api.fufiq.com/lapa",
};
const sdk = path.join(os.homedir(), "Android", "Sdk");
if (!env.ANDROID_HOME && existsSync(sdk)) env.ANDROID_HOME = sdk;

function run(command, args, cwd = process.cwd()) {
  const result = spawnSync(command, args, { cwd, env, stdio: "inherit" });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status || 1);
}

run(process.execPath, ["node_modules/expo/bin/cli", "prebuild", "--platform", "android", "--no-install"]);
run(process.platform === "win32" ? "gradlew.bat" : "./gradlew", [
  ":app:assembleRelease", "-PreactNativeArchitectures=arm64-v8a",
  "-Pkotlin.compiler.execution.strategy=in-process", "--console=plain", "--max-workers=2",
], path.resolve("android"));
const apk = path.resolve("android/app/build/outputs/apk/release/app-release.apk");
const python = path.resolve("../.venv/bin/python");
run(existsSync(python) ? python : "python3", ["scripts/verify-apk.py", apk]);
const version = JSON.parse(readFileSync("app.json", "utf8")).expo.version;
mkdirSync("../release", { recursive: true });
copyFileSync(apk, `../release/lapa-${version}.apk`);
console.log(`Готово: release/lapa-${version}.apk`);
