const palettes = await fetch(new URL("./table-slide-palettes.json", import.meta.url))
  .then(response => {
    if (!response.ok) throw new Error(`Unable to load table slide palettes: ${response.status}`);
    return response.json();
  });

const table = document.querySelector(".embla-coherence-slide-table");
if (table) {
  const applyTheme = () => {
    const root = document.documentElement;
    const palette = palettes[root.dataset.askrPalette ?? "spring-glass"];
    const appearance = root.dataset.askrTheme ?? "light";
    const colors = palette?.[appearance];
    if (!colors) return;

    for (const role of ["header", "row", "stripe", "rule", "text"]) {
      table.style.setProperty(`--embla-table-${role}`, colors[role]);
    }
  };

  applyTheme();
  document.addEventListener("askr:theme-change", applyTheme);
}
