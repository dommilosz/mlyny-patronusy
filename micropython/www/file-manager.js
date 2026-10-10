function baseUrl() {
  const el = document.getElementById("serverInput");
  const v = (el && el.value || "").trim();
  if (v) return v.replace(/\/$/, "");
  return location.origin;
}

function isMediaName(name) {
  const n = (name || "").toLowerCase();
  return n.endsWith(".bin") || n.endsWith(".pgm");
}

function validateForm() {
  const nameGif = document.getElementById("nameInputGif").value.trim();
  const gifFile = document.getElementById("gifInput").files[0];
  if (!gifFile) { showError("Wybierz plik GIF"); return false; }
  if (!nameGif) { showError("Podaj nazwę pliku .bin"); return false; }
  if (!nameGif.toLowerCase().endsWith(".bin")) { showError("Nazwa musi kończyć się na .bin"); return false; }
  return true;
}

async function refreshFileList() {
  const fileListDiv = document.getElementById("fileList");
  showLoadingState();
  try {
    const [filesRes, statusRes] = await Promise.all([
      fetch(baseUrl() + "/files", { cache: "no-store" }),
      fetch(baseUrl() + "/status", { cache: "no-store" }).catch(() => null),
    ]);
    if (!filesRes.ok) throw new Error("lista: HTTP " + filesRes.status);
    const data = await filesRes.json();
    let st = null;
    if (statusRes && statusRes.ok) {
      try { st = await statusRes.json(); } catch (e) {}
    }
    const current = (data.current || (st && (st.loaded || st.wanted)) || null);
    if (st) {
      const now = document.getElementById("now");
      const meta = document.getElementById("meta");
      if (now) now.textContent = st.loaded || st.wanted || "—";
      if (meta) meta.textContent = (st.ip || location.host) + " · " + (data.files || []).length + " plików";
    }
    displayFileList(data.files || [], current);
  } catch (err) {
    fileListDiv.innerHTML = '<div class="empty">Nie udało się pobrać listy</div>';
    showError(String(err.message || err));
  }
}

function showLoadingState() {
  const fileListDiv = document.getElementById("fileList");
  const existing = fileListDiv.querySelector(".loading");
  if (existing) existing.remove();
  const overlay = document.createElement("div");
  overlay.className = "loading";
  overlay.textContent = "Ładowanie…";
  fileListDiv.appendChild(overlay);
}

function displayFileList(files, currentFile) {
  const fileListDiv = document.getElementById("fileList");
  fileListDiv.innerHTML = "";
  const media = Array.isArray(files) ? files.filter(isMediaName) : [];

  if (!media.length) {
    fileListDiv.innerHTML = '<div class="empty">Brak plików .bin / .pgm na SD</div>';
    return;
  }

  media.forEach((file) => {
    const row = document.createElement("div");
    row.className = "file" + (file === currentFile ? " playing" : "");

    const name = document.createElement("div");
    name.className = "name";
    name.textContent = file;

    if (file === currentFile) {
      const tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = "PLAY";
      row.appendChild(tag);
    }

    row.appendChild(name);

    const playBtn = document.createElement("button");
    playBtn.type = "button";
    playBtn.className = "btn sm";
    playBtn.textContent = "Play";
    playBtn.onclick = () => fileAction("PLAY", file);

    const delBtn = document.createElement("button");
    delBtn.type = "button";
    delBtn.className = "btn sm danger";
    delBtn.textContent = "Usuń";
    delBtn.onclick = () => fileAction("DELETE", file);

    row.appendChild(playBtn);
    row.appendChild(delBtn);
    fileListDiv.appendChild(row);
  });
}

async function fileAction(action, fileName) {
  clearMessages();
  if (action === "DELETE" && !confirm("Usunąć " + fileName + "?")) return;
  const path = action === "DELETE" ? "/delete" : "/play";
  try {
    const response = await fetch(baseUrl() + path + "?name=" + encodeURIComponent(fileName));
    const text = await response.text();
    let data;
    try { data = JSON.parse(text); } catch (e) { data = { ok: response.ok }; }
    if (!response.ok || data.ok === false) throw new Error(data.error || text || response.status);
    showResult(action === "DELETE" ? "Usunięto " + fileName : "Odtwarzam " + fileName);
    await refreshFileList();
  } catch (err) {
    showError(String(err.message || err));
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
