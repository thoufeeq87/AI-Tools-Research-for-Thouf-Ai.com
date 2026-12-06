(function () {
  const form = document.getElementById("tool-form");
  const status = document.getElementById("draft-status");
  if (!form) return;
  const csrf = form.querySelector("[name=csrfmiddlewaretoken]").value;

  const post = (url, body) => fetch(url, {
    method: "POST",
    headers: { "X-CSRFToken": csrf, "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : "{}",
  });

  const fields = () => Array.from(form.elements).filter(
    (el) => el.name && el.name !== "csrfmiddlewaretoken" && el.type !== "submit" && el.type !== "button" && el.type !== "file");

  function collect() {
    const data = {};
    fields().forEach((el) => {
      if (el.type === "radio") { if (el.checked) data[el.name] = el.value; }
      else data[el.name] = el.value;
    });
    return data;
  }

  let timer, submitting = false;
  function save() {
    if (submitting) return;
    status.textContent = "Saving draft…";
    post(form.dataset.saveUrl, collect())
      .then((r) => { status.textContent = r.ok ? "Draft saved" : "Draft not saved"; })
      .catch(() => { status.textContent = "Draft not saved (offline?)"; });
  }
  const queue = () => { clearTimeout(timer); timer = setTimeout(save, 600); };
  form.addEventListener("input", queue);
  form.addEventListener("change", queue);
  form.addEventListener("submit", () => { submitting = true; clearTimeout(timer); });

  document.getElementById("clear-draft").addEventListener("click", () => {
    if (!confirm("Clear the saved draft and reset the form?")) return;
    clearTimeout(timer);
    post(form.dataset.clearUrl).then(() => {
      Array.from(form.querySelectorAll("input[type=text], textarea")).forEach((el) => (el.value = ""));
      const no = form.querySelector("input[type=radio][value=No]");
      if (no) no.checked = true;
      status.textContent = "Draft cleared";
    });
  });
})();
