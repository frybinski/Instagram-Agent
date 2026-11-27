// Sends the chosen pictures one by one, so every file shows its own progress and answer.
// Without this script the form still works: it posts all files in one request.
const form = document.getElementById("upload");
form?.addEventListener("submit", async (event) => {
  event.preventDefault();
  const results = document.getElementById("results");
  const csrf = form.elements.csrf_token.value;
  const button = form.querySelector("button");
  button.disabled = true;
  for (const file of form.elements.files.files) {
    const row = document.createElement("li");
    const bar = document.createElement("progress");
    row.className = "rounded border bg-white p-2 break-all";
    row.textContent = file.name + " ";
    row.append(bar);
    results.append(row);
    const body = new FormData();
    body.append("files", file);
    body.append("partial", "1");
    const request = new XMLHttpRequest();
    await new Promise((done) => {
      request.open("POST", form.action);
      request.setRequestHeader("X-CSRF-Token", csrf);
      request.upload.onprogress = (p) => { bar.max = p.total; bar.value = p.loaded; };
      request.onloadend = done;
      request.send(body);
    });
    // a redirect (session ended) also ends in status 200, but on another page
    const answered = request.status === 200 && new URL(request.responseURL).pathname === "/media";
    if (answered) row.outerHTML = request.responseText;
    else row.textContent = file.name + " " + form.dataset.failed;
  }
  const added = [...results.querySelectorAll("[data-asset-id]")].map((li) => li.dataset.assetId);
  if (form.elements.together.checked && added.length > 1) {
    const body = new FormData();
    for (const id of added) body.append("asset_ids", id);
    await fetch("/media/series", { method: "POST", body, headers: { "X-CSRF-Token": csrf } });
  }
  for (const li of results.querySelectorAll("[data-asset-id]")) li.removeAttribute("data-asset-id");
  form.reset();
  button.disabled = false;
  document.body.dispatchEvent(new Event("uploaded")); // the grid reloads itself (hx-trigger)
});
