const dropzone = document.getElementById("dropzone");
const input = document.getElementById("file-input");
const chooseBtn = document.getElementById("choose-btn");
const preview = document.getElementById("preview");
const analyzeBtn = document.getElementById("analyze-btn");
const results = document.getElementById("results");
const cards = document.getElementById("cards");

let files = [];

chooseBtn.addEventListener("click", () => input.click());
input.addEventListener("change", (e) => handleFiles([...e.target.files]));

["dragenter", "dragover"].forEach((evt) => {
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    e.stopPropagation();
    dropzone.classList.add("dragover");
  });
});
["dragleave", "drop"].forEach((evt) => {
  dropzone.addEventListener(evt, (e) => {
    e.preventDefault();
    e.stopPropagation();
    dropzone.classList.remove("dragover");
  });
});
dropzone.addEventListener("drop", (e) => {
  const dropped = [...e.dataTransfer.files];
  handleFiles(dropped);
});

function handleFiles(fs) {
  if (!fs.length) return;
  files = files.concat(fs.filter((f) => f.type.startsWith("image/")));
  renderPreviews();
  analyzeBtn.disabled = files.length === 0;
}

function renderPreviews() {
  preview.innerHTML = "";
  files.forEach((f) => {
    const url = URL.createObjectURL(f);
    const div = document.createElement("div");
    div.className = "preview";
    div.innerHTML = `<img src="${url}"><span class="name">${f.name}</span>`;
    preview.appendChild(div);
  });
}

analyzeBtn.addEventListener("click", async () => {
  if (!files.length) return;
  analyzeBtn.disabled = true;
  analyzeBtn.textContent = "Analyzing...";
  cards.innerHTML = "";
  results.classList.remove("hidden");

  const form = new FormData();
  files.forEach((f) => form.append("images", f, f.name));

  try {
    const res = await fetch("/analyze", { method: "POST", body: form });
    const data = await res.json();
    if (data.error) throw new Error(data.error);
    renderResults(data.results || []);
  } catch (err) {
    alert("Error: " + err.message);
  } finally {
    analyzeBtn.disabled = false;
    analyzeBtn.textContent = "Analyze";
  }
});

function renderResults(items) {
  if (!items.length) {
    cards.innerHTML = "<p>No results.</p>";
    return;
  }

  items.forEach((item) => {
    const warn = item.disorder_flag && item.disorder_flag !== "No obvious anomaly";

    const card = document.createElement("div");
    card.className = "card";
    card.innerHTML = `
      <header>
        <img class="thumb" src="${item.overlay || ""}" alt="overlay"/>
        <div>
          <div><strong>${item.filename || "image"}</strong></div>
          <div>${warn ? `<span class="badge warn">${item.disorder_flag}</span>` : `<span class="badge ok">${item.disorder_flag || "OK"}</span>`}</div>
        </div>
      </header>

      <div class="kv"><div>RBC (est.)</div><div>${item.rbc_count_est ?? "-"}</div></div>
      <div class="kv"><div>WBC (est.)</div><div>${item.wbc_count_est ?? "-"}</div></div>
      <div class="kv"><div>WBC fraction</div><div>${item.wbc_fraction}</div></div>
      <div class="kv"><div>Edge density</div><div>${item.edge_density}</div></div>

      ${item.notes && item.notes.length ? `<div class="kv"><div>Notes</div><div>${item.notes.join(", ")}</div></div>` : ""}

      ${item.overlay ? `<img class="overlay" src="${item.overlay}" alt="overlay result"/>` : ""}

      <button class="btn-download" onclick="downloadPDF('${item.id}')">
        Download PDF
      </button>
    `;
    cards.appendChild(card);
  });
}

function downloadPDF(id) {
  window.location.href = `/download_result/${id}`;
}
