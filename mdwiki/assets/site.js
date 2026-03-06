(() => {
  const searchBox = document.getElementById("searchBox");
  const results = document.getElementById("searchResults");
  if (!searchBox || !results) return;

  let index = null;
  const loadIndex = async () => {
    if (index) return index;
    try {
      const res = await fetch("assets/search-index.json", { cache: "no-store" });
      if (!res.ok) return null;
      index = await res.json();
      return index;
    } catch {
      return null;
    }
  };

  const render = (items) => {
    if (!items || items.length === 0) {
      results.hidden = true;
      results.innerHTML = "";
      return;
    }
    const inner = document.createElement("div");
    inner.className = "search-results-inner";
    for (const it of items.slice(0, 12)) {
      const a = document.createElement("a");
      a.href = it.href;
      a.textContent = it.title;
      inner.appendChild(a);
    }
    results.innerHTML = "";
    results.appendChild(inner);
    results.hidden = false;
  };

  const PUNCT = {
    "，": ",",
    "。": ".",
    "：": ":",
    "；": ";",
    "！": "!",
    "？": "?",
    "（": "(",
    "）": ")",
    "【": "[",
    "】": "]",
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
    "、": ",",
  };

  const normalize = (s) => {
    let t = (s || "").normalize("NFKC").toLowerCase();
    let out = "";
    for (const ch of t) out += PUNCT[ch] ?? ch;
    return out.replace(/\s+/g, " ").trim();
  };

  searchBox.addEventListener("input", async () => {
    const q = normalize(searchBox.value);
    if (!q) {
      render([]);
      return;
    }
    const idx = await loadIndex();
    if (!idx) return;
    const hits = [];
    for (const item of idx.pages) {
      const hay = normalize(item.title + " " + (item.aliases || []).join(" "));
      if (hay.includes(q)) hits.push(item);
    }
    render(hits.map((h) => ({ title: h.title, href: h.href })));
  });

  document.addEventListener("click", (e) => {
    if (!results.contains(e.target) && e.target !== searchBox) {
      render([]);
    }
  });
})();
