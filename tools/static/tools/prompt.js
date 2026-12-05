(function () {
  const data = document.getElementById("prompts-data");
  const site = document.getElementById("id_website");
  const name = document.getElementById("id_name");
  if (!data || !site || !name) return;
  const prompts = JSON.parse(data.textContent);

  const build = (key) => prompts[key]
    .replaceAll("{WEBSITE}", site.value.trim() || "[paste the tool website]")
    .replaceAll("{NAME}", name.value.trim() || "[tool name]");

  function fallbackCopy(text) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand("copy");
    ta.remove();
    return ok;
  }

  document.querySelectorAll("[data-copy-prompt]").forEach((btn) => {
    const label = btn.textContent;
    btn.addEventListener("click", async () => {
      const text = build(btn.dataset.copyPrompt);
      let ok = false;
      try { await navigator.clipboard.writeText(text); ok = true; }
      catch (e) { ok = fallbackCopy(text); }
      btn.textContent = ok ? "Copied ✓" : "Copy failed";
      setTimeout(() => (btn.textContent = label), 2000);
    });
  });
})();
