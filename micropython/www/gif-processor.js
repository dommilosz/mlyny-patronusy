// gif-processor.js
// Moduł do przetwarzania i konwersji plików GIF

let previewTimeout = null;

function resizeImageData(imageData, targetWidth, targetHeight) {
  const tempCanvas = document.createElement("canvas");
  tempCanvas.width = imageData.width;
  tempCanvas.height = imageData.height;
  const tempCtx = tempCanvas.getContext("2d");
  tempCtx.putImageData(imageData, 0, 0);

  const finalCanvas = document.createElement("canvas");
  finalCanvas.width = targetWidth;
  finalCanvas.height = targetHeight;
  const finalCtx = finalCanvas.getContext("2d");
  finalCtx.drawImage(tempCanvas, 0, 0, targetWidth, targetHeight);
  return finalCtx.getImageData(0, 0, targetWidth, targetHeight);
}

function coalesceFrames(frames, maxFrames = 32) {
  let maxWidth = 0, maxHeight = 0;

  // Ustal maksymalne rozmiary obrazu
  for (const frame of frames) {
    const { dims } = frame;
    maxWidth = Math.max(maxWidth, dims.left + dims.width);
    maxHeight = Math.max(maxHeight, dims.top + dims.height);
  }

  const width = 240;
  const height = 240;

  const canvas = document.createElement("canvas");
  canvas.width = maxWidth;
  canvas.height = maxHeight;
  const ctx = canvas.getContext("2d");

  let coalesced = [];

  // Bufor stanu poprzedniego obrazu
  let prevImageData = ctx.createImageData(maxWidth, maxHeight);
  prevImageData.data.fill(0); // przezroczyste RGBA

  for (const frame of frames) {
    const { dims, patch } = frame;

    // Skopiuj stan z poprzedniego bufora
    const imageData = ctx.createImageData(maxWidth, maxHeight);
    imageData.data.set(prevImageData.data);

    // Nadpisuj tylko nieprzezroczyste piksele z patcha
    for (let y = 0; y < dims.height; y++) {
      for (let x = 0; x < dims.width; x++) {
        const patchIndex = (y * dims.width + x) * 4;
        const canvasIndex = ((y + dims.top) * maxWidth + (x + dims.left)) * 4;

        const alpha = patch[patchIndex + 3];
        if (alpha > 0) {
          for (let i = 0; i < 4; i++) {
            imageData.data[canvasIndex + i] = patch[patchIndex + i];
          }
        }
      }
    }

    // Zaktualizuj stan bufora na kolejną klatkę
    prevImageData.data.set(imageData.data);

    // Przeskaluj do 240x240
    const resizedImageData = resizeImageData(imageData, width, height);

    coalesced.push({
      ...frame,
      imageData: resizedImageData
    });
  }

  while (coalesced.length > maxFrames) {
    // Oblicz całkowity delay z całej animacji
    const totalDelay = coalesced.reduce((sum, frame) => sum + frame.delay, 0);
    
    // Oblicz ile klatek trzeba usunąć
    const framesToRemove = coalesced.length - maxFrames;
    const totalFrames = coalesced.length;
    const removalStep = totalFrames / (framesToRemove + 1); // rozłóż usuwanie równomiernie
    
    // Zaznacz klatki do usunięcia
    const toRemove = new Set();
    for (let i = 0; i < framesToRemove; i++) {
      toRemove.add(Math.floor((i + 1) * removalStep));
    }
    
    // Usuń klatki i rozłóż ich delay
    let delayCarryover = 0;
    coalesced = coalesced.filter((frame, i) => {
      if (toRemove.has(i)) {
        delayCarryover += frame.delay;
        return false;
      }
      
      // Rozłóż delay z poprzednich usuniętych klatek
      if (delayCarryover > 0) {
        frame.delay += delayCarryover;
        delayCarryover = 0;
      }
      
      return true;
    });
    
    // Jeśli został jakiś delay, dodaj go do ostatniej klatki
    if (delayCarryover > 0 && coalesced.length > 0) {
      coalesced[coalesced.length - 1].delay += delayCarryover;
    }
  }
  
  // Wyrównaj delay dla płynnego zapętlenia - rozłóż całkowity delay równomiernie
  if (coalesced.length > 0) {
    const totalDelay = coalesced.reduce((sum, frame) => sum + frame.delay, 0);
    const averageDelay = Math.round(totalDelay / coalesced.length);
    coalesced.forEach(frame => {
      frame.delay = averageDelay;
    });
  }
  return coalesced;
}

async function previewGif() {
  const gifInput = document.getElementById("gifInput");
  const canvas = document.getElementById("canvas");
  const ctx = canvas.getContext("2d");
  const maxFrames = parseInt(document.getElementById("maxFrames").value);
  const errorDiv = document.getElementById("error");
  const resultDiv = document.getElementById("result");

  if (!gifInput.files[0]) return alert("Wybierz plik .gif");
  if (typeof GIF === "undefined") {
    if (errorDiv) errorDiv.textContent = "Brak gifuct-js (GIF)";
    return;
  }

  if (previewTimeout) {
    clearTimeout(previewTimeout);
    previewTimeout = null;
  }
  if (errorDiv) errorDiv.textContent = "";
  if (resultDiv) resultDiv.textContent = "Ładowanie podglądu…";

  try {
    const arrayBuffer = await gifInput.files[0].arrayBuffer();
    const gif = new GIF(arrayBuffer);
    const rawFrames = gif.decompressFrames(true);
    if (!rawFrames || !rawFrames.length) {
      throw new Error("GIF bez klatek");
    }
    const frames = coalesceFrames(rawFrames, maxFrames);

    const frameSize = 240 * 240 * 2;
    const headerSize = 2 + frames.length * 6;
    const contentSize = headerSize + frames.length * frameSize;
    const totalSizeWithHeader = 4 + contentSize;

    const infoDiv = document.createElement("div");
    infoDiv.id = "gifInfo";
    infoDiv.style.cssText =
      "margin-top: 1em; padding: 1em; background-color: #e7f3ff; border-radius: 4px; border-left: 4px solid #007bff;";
    infoDiv.innerHTML =
      "<strong>Informacje o GIF:</strong><br>" +
      "Klatki: <strong>" + frames.length + "</strong><br>" +
      "Rozmiar .bin: <strong>" + (totalSizeWithHeader / 1024).toFixed(2) + " KB</strong>";

    const host =
      document.getElementById("gifInfoHost") ||
      canvas.parentNode;
    const existingInfo = document.getElementById("gifInfo");
    if (existingInfo) existingInfo.replaceWith(infoDiv);
    else host.appendChild(infoDiv);

    canvas.style.display = "block";
    let frameIndex = 0;

    function drawNextFrame() {
      const frame = frames[frameIndex];
      ctx.putImageData(frame.imageData, 0, 0);
      frameIndex = (frameIndex + 1) % frames.length;
      const delay = Math.max(20, frame.delay || 100);
      previewTimeout = setTimeout(drawNextFrame, delay);
    }

    drawNextFrame();
    if (resultDiv) resultDiv.textContent = "Podgląd OK (" + frames.length + " klatek)";
  } catch (err) {
    if (errorDiv) errorDiv.textContent = "Podgląd: " + (err.message || err);
    if (resultDiv) resultDiv.textContent = "";
  }
}

async function convertGifToRGB565(gifInput, canvas) {
  const ctx = canvas.getContext("2d");
  const maxFrames = parseInt(document.getElementById("maxFrames").value);
  
  const arrayBuffer = await gifInput.files[0].arrayBuffer();
  const gif = new GIF(arrayBuffer);
  const frames = coalesceFrames(gif.decompressFrames(true), maxFrames);

  // Oblicz rozmiar zawartości (bez pierwszych 4 bajtów na wielkość)
  const frameSize = 240 * 240 * 2; // RGB565: 2 bajty na pixel
  const headerSize = 2 + frames.length * 6; // [1, frame_count] + dla każdej klatki: [0, 0, 240, 240, delay_high, delay_low]
  const contentSize = headerSize + frames.length * frameSize;

  // Najpierw utwórz chunks bez wielkości
  const chunks = [1, frames.length];
  const frameb = [];

  for (let idx = 0; idx < frames.length; idx++) {
    const frame = frames[idx];
    ctx.putImageData(frame.imageData, 0, 0);

    const fullData = ctx.getImageData(0, 0, 240, 240);
    const d = fullData.data;
    const delay = frame.delay;

    frameb.push([]);
    const buf565 = new Uint8Array(240 * 240 * 2);
    let j = 0;
    for (let y = 0; y < 240; y++) {
      for (let x = 0; x < 240; x++) {
        const idx = ((y * 240) + x) * 4;
        const r = d[idx] >> 3;
        const g = d[idx + 1] >> 2;
        const b = d[idx + 2] >> 3;
        const v = (r << 11) | (g << 5) | b;
        buf565[j++] = v >> 8;
        buf565[j++] = v & 0xFF;
      }
    }

    chunks.push(0, 0, 240, 240, (delay & 0xff00) >> 8, delay & 0xff);
    frameb[idx].push(buf565);
  }

  for (let i = 0; i < frameb.length; i++) {
    chunks.push(...frameb[i][0]);
  }

  // Utwórz tablicę z wielkością na początku (4 bajty, big-endian)
  const contentArray = new Uint8Array(chunks);
  const sizeArray = new Uint8Array(4);
  sizeArray[0] = (contentSize >> 24) & 0xFF;
  sizeArray[1] = (contentSize >> 16) & 0xFF;
  sizeArray[2] = (contentSize >> 8) & 0xFF;
  sizeArray[3] = contentSize & 0xFF;

  // Połącz wielkość z zawartością
  const finalArray = new Uint8Array(4 + contentArray.length);
  finalArray.set(sizeArray, 0);
  finalArray.set(contentArray, 4);

  const blob = new Blob([finalArray], { type: "application/octet-stream" });
  return blob;
}

function downloadBinFile(blob, filename) {
  // Utwórz link do pobierania
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
