document.getElementById("serverInput").value = location.origin;
document.getElementById("previewBtn").addEventListener("click", previewGif);
document.getElementById("refreshBtn").addEventListener("click", refreshFileList);

document.getElementById("maxFrames").addEventListener("input", (e) => {
  document.getElementById("maxFramesValue").textContent = e.target.value;
});

document.getElementById("downloadBtn").addEventListener("click", async () => {
  const gifInput = document.getElementById("gifInput");
  const canvas = document.getElementById("canvas");
  let name = document.getElementById("nameInputGif").value.trim();
  const resultDiv = document.getElementById("result");
  const errorDiv = document.getElementById("error");
  resultDiv.textContent = "";
  errorDiv.textContent = "";

  if (!gifInput.files[0]) return alert("Wybierz plik .gif");
  if (!name) name = "output.bin";

  try {
    const blob = await convertGifToRGB565(gifInput, canvas);
    downloadBinFile(blob, name);
    resultDiv.textContent = "Pobrano " + name + " (" + Math.round(blob.size / 1024) + " KB)";
  } catch (err) {
    errorDiv.textContent = String(err.message || err);
  }
});

document.getElementById("convertBtn").addEventListener("click", async () => {
  if (!validateForm()) return;

  const gifInput = document.getElementById("gifInput");
  const canvas = document.getElementById("canvas");
  const name = document.getElementById("nameInputGif").value.trim();
  const resultDiv = document.getElementById("result");
  const errorDiv = document.getElementById("error");
  const btn = document.getElementById("convertBtn");
  const playAfter = document.getElementById("upplay").checked;

  resultDiv.textContent = "";
  errorDiv.textContent = "";
  btn.disabled = true;
  try {
    resultDiv.textContent = "Konwersja GIF → RGB565…";
    const blob = await convertGifToRGB565(gifInput, canvas);
    resultDiv.textContent = "Upload " + name + " (" + Math.round(blob.size / 1024) + " KB)…";
    const d = await uploadBlob(blob, name, playAfter);
    resultDiv.textContent =
      "Wgrano " + (d.name || name) + (d.played ? " i odtwarzam" : "");
    await refreshFileList();
  } catch (err) {
    errorDiv.textContent = String(err.message || err);
  } finally {
    btn.disabled = false;
  }
});

setTimeout(refreshFileList, 200);
