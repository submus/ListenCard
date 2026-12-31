// Opens the numbers with the password. The file is locked (AES), so nothing here or in it
// gives the numbers away. .github/scripts/stats.mjs makes the file.
{
  const url = "https://raw.githubusercontent.com/submus/ListenCard/stats/stats.json";
  const $ = (id) => document.getElementById(id);
  const sum = (numbers) => numbers.reduce((total, number) => total + number, 0);
  const show = (number) => number.toLocaleString("en");
  const day = (date) => new Date(date).toLocaleDateString("en", { dateStyle: "medium", timeZone: "UTC" });
  const unpack = (text) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0));

  async function unlock(file, password) {
    const raw = await crypto.subtle.importKey("raw", new TextEncoder().encode(password), "PBKDF2", false, ["deriveKey"]);
    const key = await crypto.subtle.deriveKey(
      { name: "PBKDF2", hash: "SHA-256", salt: unpack(file.salt), iterations: file.rounds }, raw,
      { name: "AES-GCM", length: 256 }, false, ["decrypt"]);
    const data = await crypto.subtle.decrypt({ name: "AES-GCM", iv: unpack(file.iv) }, key, unpack(file.data));
    return JSON.parse(new TextDecoder().decode(data));
  }

  function draw({ updated, versions, clones, recentCloners }) {
    const list = Object.entries(versions).sort((a, b) => b[1].published.localeCompare(a[1].published));
    $("total").textContent = show(sum(list.flatMap(([, { files }]) => Object.values(files))));
    for (const el of document.querySelectorAll("[data-file]")) {
      el.textContent = show(sum(list.map(([, { files }]) => files[el.dataset.file] ?? 0)));
    }
    for (const [version, { published, files }] of list) {
      const row = $("versions").insertRow();
      for (const text of [version, day(published), show(sum(Object.values(files)))]) row.insertCell().textContent = text;
    }
    const days = Object.keys(clones).sort();
    $("clones").textContent = show(sum(Object.values(clones)));
    $("since").textContent = days.length ? `Since ${day(days[0])}` : "None yet";
    $("cloners").textContent = show(recentCloners);
    $("updated").textContent = new Date(updated).toLocaleString("en", { dateStyle: "medium", timeStyle: "short" });
    $("login").hidden = true;
    $("numbers").hidden = false;
  }

  async function open(password) {
    let response;
    try {
      response = await fetch(url, { cache: "no-cache" });
    } catch {
      return "Couldn't reach GitHub. Check your connection and try again.";
    }
    if (response.status === 404) return "There are no numbers yet. Run the Stats workflow on GitHub first.";
    if (!response.ok) return `GitHub answered with an error (${response.status}). Try again later.`;
    const file = await response.json();
    let stats;
    try {
      stats = await unlock(file, password);
    } catch {
      return "That password is not right.";
    }
    draw(stats);
    return "";
  }

  $("login").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = $("login").querySelector("button");
    button.disabled = true;
    $("status").textContent = "Checking...";
    $("status").textContent = await open($("password").value);
    button.disabled = false;
  });
}
