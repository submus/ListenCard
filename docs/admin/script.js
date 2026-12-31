// Adds up the download counts that GitHub keeps for each published release.
{
  const url = "https://api.github.com/repos/submus/ListenCard/releases?per_page=100";
  const sum = (files) => files.reduce((total, file) => total + file.download_count, 0);
  const show = (number) => number.toLocaleString("en");

  function draw(releases) {
    const files = releases.flatMap((release) => release.assets);
    document.getElementById("total").textContent = show(sum(files));
    for (const el of document.querySelectorAll("[data-file]")) {
      el.textContent = show(sum(files.filter((file) => file.name === el.dataset.file)));
    }
    for (const release of releases) {
      const row = document.getElementById("versions").insertRow();
      const date = new Date(release.published_at).toLocaleDateString("en", { dateStyle: "medium" });
      for (const text of [release.tag_name, date, show(sum(release.assets))]) row.insertCell().textContent = text;
    }
    document.getElementById("status").textContent = "All versions together, straight from GitHub.";
    document.getElementById("numbers").hidden = false;
  }

  async function load() {
    const status = document.getElementById("status");
    try {
      const response = await fetch(url);
      if (response.ok) draw(await response.json());
      else if (response.status === 403 || response.status === 429) {
        status.textContent = "GitHub only allows a limited number of checks per hour. Try again later.";
      } else status.textContent = `GitHub answered with an error (${response.status}). Try again later.`;
    } catch {
      status.textContent = "Couldn't reach GitHub. Check your connection and reload the page.";
    }
  }
  load();
}
