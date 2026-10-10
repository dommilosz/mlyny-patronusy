// Zarządzanie plikami na ESP (API /files /play /delete /upload)

function baseUrl() {
  const v = document.getElementById("serverInput").value.trim();
  if (v) return v.replace(/\/$/, "");
  return location.origin;
}

function isMediaName(name) {
  const n = (name || "").toLowerCase();
  return n.endsWith(".bin") || n.endsWith(".pgm");
}

function validateForm() {
  const err = document.getElementById("error");
  const nameGif = document.getElementById("nameInputGif").value.trim();
  const gifFile = document.getElementById("gifInput").files[0];
  if (!nameGif) { err.textContent = "Podaj nazwę .bin"; return false; }
  if (!nameGif.toLowerCase().endsWith(".bin")) { err.textContent = "Nazwa musi kończyć się na .bin"; return false; }
  if (!gifFile) { err.textContent = "Wybierz plik GIF"; return false; }
  return true;
}

async function refreshFileList() {
  const fileListDiv = document.getElementById("fileList");
  showLoadingState();
  try {
    const response = await fetch(baseUrl() + "/files", { cache: "no-store" });
    if (!response.ok) throw new Error("lista: HTTP " + response.status);
    const data = await response.json();
    displayFileList(data.files || [], data.current || null);
  } catch (err) {
    fileListDiv.innerHTML = "";
    document.getElementById("error").textContent = String(err.message || err);
  }
}

function showLoadingState() {
  const fileListDiv = document.getElementById("fileList");
  const existingLoader = fileListDiv.querySelector(".loading-overlay");
  if (existingLoader) existingLoader.remove();
  const overlay = document.createElement("div");
  overlay.className = "loading-overlay";
  overlay.style.cssText = "position:absolute;inset:0;background:rgba(255,255,255,0.8);display:flex;align-items:center;justify-content:center;border-radius:4px;z-index:1000;";
  overlay.innerHTML = "<div style='color:#666'>Ładowanie…</div>";
  if (!fileListDiv.style.position) fileListDiv.style.position = "relative";
  fileListDiv.appendChild(overlay);
}

function displayFileList(files, currentFile) {
  const fileListDiv = document.getElementById("fileList");
  fileListDiv.innerHTML = "";

  const media = Array.isArray(files) ? files.filter((f) => isMediaName(f)) : [];

  if (currentFile) {
    const currentDiv = document.createElement("div");
    currentDiv.style.cssText = "background:#e7f3ff;border-left:4px solid #007bff;padding:1em;margin-bottom:1.5em;border-radius:4px;";
    currentDiv.innerHTML = "<strong>Aktualnie:</strong> <span style='color:#007bff;font-weight:bold'>" + currentFile + "</span>";
    fileListDiv.appendChild(currentDiv);
  }

  if (media.length === 0) {
    fileListDiv.innerHTML += '<div class="no-files">Brak plików .bin / .pgm</div>';
    return;
  }

  const listHeader = document.createElement("h3");
  listHeader.textContent = "Pliki na SD:";
  fileListDiv.appendChild(listHeader);

  const table = document.createElement("table");
  const thead = document.createElement("thead");
  const tbody = document.createElement("tbody");
  thead.innerHTML = "<tr><th>Nazwa</th><th style='width:200px;text-align:center'>Akcje</th></tr>";

  media.forEach((file) => {
    const row = document.createElement("tr");
    if (file === currentFile) row.style.backgroundColor = "#fff3cd";

    const fileNameCell = document.createElement("td");
    fileNameCell.innerHTML = file === currentFile ? "▶ <strong>" + file + "</strong>" : file;

    const actionsCell = document.createElement("td");
    actionsCell.className = "action-buttons";

    const playBtn = document.createElement("button");
    playBtn.textContent = "PLAY";
    playBtn.onclick = () => fileAction("PLAY", file);

    const deleteBtn = document.createElement("button");
    deleteBtn.textContent = "DELETE";
    deleteBtn.style.backgroundColor = "#dc3545";
    deleteBtn.onclick = () => fileAction("DELETE", file);

    actionsCell.appendChild(playBtn);
    actionsCell.appendChild(deleteBtn);
    row.appendChild(fileNameCell);
    row.appendChild(actionsCell);
    tbody.appendChild(row);
  });

  table.appendChild(thead);
  table.appendChild(tbody);
  fileListDiv.appendChild(table);
}

async function fileAction(action, fileName) {
  const resultDiv = document.getElementById("result");
  const errorDiv = document.getElementById("error");
  resultDiv.textContent = "";
  errorDiv.textContent = "";

  const path = action === "DELETE" ? "/delete" : "/play";
  const fullUrl = baseUrl() + path + "?name=" + encodeURIComponent(fileName);

  try {
    const response = await fetch(fullUrl);
    const text = await response.text();
    let data;
    try { data = JSON.parse(text); } catch (e) { data = { ok: response.ok }; }
    if (!response.ok || data.ok === false) throw new Error(data.error || text || response.status);
    resultDiv.textContent = action + " OK: " + fileName;
    await refreshFileList();
  } catch (err) {
    errorDiv.textContent = String(err.message || err);
  }
}

function uploadBlob(blob, name, playAfter) {
  return new Promise((resolve, reject) => {
    const bar = document.getElementById("ubar");
    const fill = document.getElementById("ufill");
    if (bar) { bar.style.display = "block"; fill.style.width = "0%"; }

    const q = "/upload?name=" + encodeURIComponent(name) + (playAfter ? "&play=1" : "");
    const xhr = new XMLHttpRequest();
    xhr.open("POST", baseUrl() + q);
    xhr.setRequestHeader("Content-Type", "application/octet-stream");
    xhr.upload.onprogress = (ev) => {
      if (ev.lengthComputable && fill) {
        fill.style.width = Math.round((100 * ev.loaded) / ev.total) + "%";
      }
    };
    xhr.onload = () => {
      try {
        const d = JSON.parse(xhr.responseText || "{}");
        if (xhr.status >= 200 && xhr.status < 300 && d.ok !== false) {
          if (fill) fill.style.width = "100%";
          resolve(d);
        } else reject(new Error(d.error || ("HTTP " + xhr.status)));
      } catch (e) {
        reject(new Error(xhr.responseText || e.message));
      }
    };
    xhr.onerror = () => reject(new Error("błąd sieci"));
    xhr.send(blob);
  });
}
