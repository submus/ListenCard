// Plays the sample songs in the picture at the top of the page.
{
  const songs = [
    { title: "Last Train to Summer", artist: "Paper Lanterns", album: "Golden Hour", length: 200, at: 65 },
    { title: "Harbour Lights", artist: "The Night Ferry", album: "Low Tide", length: 247, at: 12 },
    { title: "Rooftop Radio", artist: "Mina Vale", album: "Fifth Floor", length: 178, at: 31 },
  ];
  let current = 0;
  let played = songs[0].at;

  const time = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

  function drawTime() {
    const { length } = songs[current];
    document.getElementById("played").textContent = time(played);
    document.getElementById("length").textContent = time(length);
    for (const bar of document.querySelectorAll(".bar i")) bar.style.width = `${(100 * played) / length}%`;
  }

  function play(index) {
    current = index % songs.length;
    played = songs[current].at;
    for (const el of document.querySelectorAll("[data-song]")) el.textContent = songs[current][el.dataset.song];
    for (const use of document.querySelectorAll(".cover use")) use.setAttribute("href", `#cover-${current}`);
    drawTime();
  }

  const next = document.getElementById("next");
  next.hidden = false;
  next.addEventListener("click", () => play(current + 1));
  setInterval(() => {
    if (++played > songs[current].length) play(current + 1);
    else drawTime();
  }, 1000);
  drawTime();
}
