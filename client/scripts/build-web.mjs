import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { readFile, readdir, writeFile } from "node:fs/promises";
import path from "node:path";

// одна команда для локальной сборки и деплоя: SW получает точные файлы
// этой версии, включая JS и шрифты, до первого запуска без сети
const output = path.resolve(process.argv[2] || "dist");
const result = spawnSync(process.execPath, ["node_modules/expo/bin/cli", "export", "-p", "web", "--output-dir", output], {
  stdio: "inherit",
  env: { ...process.env, NODE_ENV: "production", EXPO_NO_DOTENV: "1", EXPO_PUBLIC_API_URL: "", EXPO_PUBLIC_API_FALLBACK_URL: "" },
});
if (result.status !== 0) process.exit(result.status || 1);

async function files(directory, prefix = "") {
  const entries = await readdir(directory, { withFileTypes: true });
  const nested = await Promise.all(entries.map(async (entry) => {
    const relative = path.posix.join(prefix, entry.name);
    return entry.isDirectory() ? files(path.join(directory, entry.name), relative) : [relative];
  }));
  return nested.flat();
}

const shell = ["/", ...(await files(output)).filter((file) =>
  /\.(js|css|ttf|woff2?|png|ico|webmanifest|html)$/.test(file) && file !== "sw.js"
).sort().map((file) => `/${file}`)];
const hash = createHash("sha256");
for (const file of shell.filter((file) => file !== "/")) hash.update(await readFile(path.join(output, file)));
const version = hash.digest("hex").slice(0, 16);
const template = await readFile("public/sw.js", "utf8");
await writeFile(path.join(output, "sw.js"), template
  .replace('"petcare-shell-dev"', JSON.stringify(`petcare-shell-${version}`))
  .replace('const SHELL = ["/", "/manifest.webmanifest", "/icons/icon-192.png"];', `const SHELL = ${JSON.stringify(shell)};`));
console.log(`PWA: ${shell.length} файлов оболочки, версия ${version}`);
