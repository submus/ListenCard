// Collects the download and git clone counts, locks them with the admin password
// and saves them on the "stats" branch, where the /admin page of the website reads them.
import { pathToFileURL } from "node:url";

const ROUNDS = 600_000; // makes guessing the password slow; docs/admin/script.js reads it from the file
const MIN_LENGTH = 16;

async function key(password, salt, rounds) {
  const raw = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveKey"]);
  return crypto.subtle.deriveKey(
    { name: "PBKDF2", hash: "SHA-256", salt, iterations: rounds }, raw,
    { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
}
const pack = (bytes) => Buffer.from(bytes).toString("base64");
const unpack = (text) => Buffer.from(text, "base64");

export async function lock(stats, password) {
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const data = await crypto.subtle.encrypt(
    { name: "AES-GCM", iv }, await key(password, salt, ROUNDS), new TextEncoder().encode(JSON.stringify(stats)));
  return { rounds: ROUNDS, salt: pack(salt), iv: pack(iv), data: pack(data) };
}

export async function unlock(file, password) {
  const data = await crypto.subtle.decrypt(
    { name: "AES-GCM", iv: unpack(file.iv) }, await key(password, unpack(file.salt), file.rounds), unpack(file.data));
  return JSON.parse(new TextDecoder().decode(data));
}

// GitHub forgets clones after 14 days, and downloads when a release is deleted, so the old numbers are kept.
export function merge(old, releases, clones, now) {
  const versions = { ...old?.versions };
  for (const release of releases.filter((r) => !r.draft)) {
    const files = { ...versions[release.tag_name]?.files };
    for (const { name, download_count } of release.assets) files[name] = Math.max(files[name] ?? 0, download_count);
    versions[release.tag_name] = { published: release.published_at, files };
  }
  const days = { ...old?.clones };
  for (const { timestamp, count } of clones.clones) {
    const day = timestamp.slice(0, 10);
    if (count) days[day] = Math.max(days[day] ?? 0, count);
  }
  return { updated: now, versions, clones: days, recentCloners: clones.uniques };
}

async function main() {
  const { ADMIN_PASSWORD: password = "", TRAFFIC_TOKEN, GH_TOKEN, REPO, START_OVER } = process.env;
  if (!TRAFFIC_TOKEN) throw new Error("Add the TRAFFIC_TOKEN secret first.");
  if (password.length < MIN_LENGTH) throw new Error(`Add an ADMIN_PASSWORD secret of at least ${MIN_LENGTH} characters.`);

  async function github(path, { token = GH_TOKEN, method = "GET", body, missingOk } = {}) {
    const response = await fetch(`https://api.github.com/repos/${REPO}/${path}`, {
      method, body: body && JSON.stringify(body),
      headers: { authorization: `Bearer ${token}`, accept: "application/vnd.github+json" },
    });
    if (missingOk && response.status === 404) return null;
    if (!response.ok) throw new Error(`GitHub answered ${response.status} for ${path}`);
    return response.json();
  }

  let old = null;
  const saved = await github("contents/stats.json?ref=stats", { missingOk: true });
  if (saved && START_OVER !== "true") {
    try {
      old = await unlock(JSON.parse(unpack(saved.content)), password);
    } catch {
      throw new Error("The saved numbers don't open with this password. Put the old password back, " +
        "or run this workflow by hand with \"Start over\" to drop the old numbers.");
    }
  }

  const stats = merge(old, await github("releases?per_page=100"),
    await github("traffic/clones", { token: TRAFFIC_TOKEN }), new Date().toISOString());
  const content = JSON.stringify(await lock(stats, password));

  // One commit that replaces the last one, so the branch doesn't fill up with old copies.
  const tree = await github("git/trees", { method: "POST",
    body: { tree: [{ path: "stats.json", mode: "100644", type: "blob", content }] } });
  const commit = await github("git/commits", { method: "POST",
    body: { message: "Update the numbers for the admin page", tree: tree.sha, parents: [] } });
  if (await github("git/ref/heads/stats", { missingOk: true })) {
    await github("git/refs/heads/stats", { method: "PATCH", body: { sha: commit.sha, force: true } });
  } else {
    await github("git/refs", { method: "POST", body: { ref: "refs/heads/stats", sha: commit.sha } });
  }
  console.log("Saved.");
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  main().catch((error) => {
    console.log(`::error::${error.message}`);
    process.exit(1);
  });
}
