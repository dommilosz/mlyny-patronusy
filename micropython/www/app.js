(function () {
  const gifInput = document.getElementById("gifInput");
  const drop = document.getElementById("drop");
  const dropLabel = document.getElementById("dropLabel");
  const nameInput = document.getElementById("nameInputGif");

  document.getElementById("serverInput").value = location.origin;

  function setFile(file) {
    if (!file) return;
    const dt = new DataTransfer();
    dt.items.add(file);
    gifInput.files = dt.files;
    dropLabel.textContent = file.name;
    if (!nameInput.value.trim()) {
      let n = file.name.replace(/\.[^.]+$/, "") + ".bin";
      n = n.replace(/[^\w.\-]+/g, "_");
      nameInput.value = n;
    }
    clearMessages();
  }

  drop.addEventListener("click", () => gifInput.click());
  drop.addEventListener("keydown", (e) => {
    if (e.key === "Enter" || e.key === " ") { e.preventDefault(); gifInput.click(); }
  });
  gifInput.addEventListener("change", () => {
    if (gifInput.files[0]) setFile(gifInput.files[0]);
  });

  ["dragenter", "dragover"].forEach((ev) => {
    drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.add("over"); });
  });
  ["dragleave", "drop"].forEach((ev) => {
    drop.addEventListener(ev, (e) => { e.preventDefault(); drop.classList.remove("over"); });
  });
  drop.addEventListener("drop", (e) => {
    const f = e.dataTransfer.files && e.dataTransfer.files[0];
    if (f) setFile(f);
  });

  document.getElementById("previewBtn").addEventListener("click", previewGif);
  document.getElementById("refreshBtn").addEventListener("click", refreshFileList);

  document.getElementById("maxFrames").addEventListener("input", (e) => {
    document.getElementById("maxFramesValue").textContent = e.target.value;
  });

  document.getElementById("downloadBtn").addEventListener("click", async () => {
    const canvas = document.getElementById("canvas");
    let name = nameInput.value.trim();
    clearMessages();
    if (!gifInput.files[0]) return showError("Wybierz plik GIF");
    if (!name) name = "output.bin";
    try {
      showResult("Konwersja…");
      const blob = await convertGifToRGB565(gifInput, canvas);
      downloadBinFile(blob, name);
      showResult("Pobrano " + name + " (" + Math.round(blob.size / 1024) + " KB)");
    } catch (err) {
      showError(String(err.message || err));
    }
  });

  document.getElementById("convertBtn").addEventListener("click", async () => {
    if (!validateForm()) return;
    const canvas = document.getElementById("canvas");
    const name = nameInput.value.trim();
    const btn = document.getElementById("convertBtn");
    const playAfter = document.getElementById("upplay").checked;
    clearMessages();
    btn.disabled = true;
    try {
      showResult("Konwersja GIF → RGB565…");
      const blob = await convertGifToRGB565(gifInput, canvas);
      showResult("Wysyłanie " + name + " (" + Math.round(blob.size / 1024) + " KB)…");
      const d = await uploadBlob(blob, name, playAfter);
      showResult("Wgrano " + (d.name || name) + (d.played ? " · odtwarzam" : ""));
      await refreshFileList();
    } catch (err) {
      showError(String(err.message || err));
    } finally {
      btn.disabled = false;
    }
  });

  setTimeout(refreshFileList, 150);
  setInterval(refreshFileList, 8000);
})();
