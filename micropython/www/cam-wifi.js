(function () {
  let camTimer = null;
  let camBusy = false;

  function wifiToast(msg, ok) {
    const el = document.getElementById("wifiToast");
    if (!el) return;
    el.textContent = msg || "";
    el.className = "msg " + (ok === true ? "ok" : ok === false ? "err" : "");
  }

  function formatWifi(w) {
    if (!w) return "—";
    const sta = w.sta || {};
    const ap = w.ap || {};
    const parts = [];
    parts.push("tryb: " + (w.mode || "?"));
    if (sta.connected) {
      parts.push("STA " + (sta.ssid || w.ssid_cfg || "?") + " · " + (sta.ip || ""));
      if (sta.rssi != null && typeof sta.rssi === "number" && sta.rssi < 0) {
        parts.push(sta.rssi + " dBm");
      }
    } else if (w.ssid_cfg) {
      parts.push("zapisane: " + w.ssid_cfg + " (niepołączone)");
    }
    if (ap.active) {
      parts.push("AP " + (ap.ssid || "") + " · " + (ap.ip || ""));
    }
    return parts.join(" · ");
  }

  async function refreshWifi() {
    const statusEl = document.getElementById("wifiStatus");
    try {
      const r = await fetch(baseUrl() + "/wifi", { cache: "no-store" });
      if (!r.ok) throw new Error("HTTP " + r.status);
      const d = await r.json();
      if (statusEl) statusEl.textContent = formatWifi(d);
      const ssid = document.getElementById("wifiSsid");
      if (ssid && !ssid.value && d.ssid_cfg) ssid.value = d.ssid_cfg;
      return d;
    } catch (err) {
      if (statusEl) statusEl.textContent = "błąd statusu WiFi";
      wifiToast(String(err.message || err), false);
    }
  }

  async function saveWifi() {
    const ssid = (document.getElementById("wifiSsid").value || "").trim();
    const passEl = document.getElementById("wifiPass");
    const password = passEl.value;
    const reconnect = document.getElementById("wifiReconnect").checked;
    if (!ssid) return wifiToast("Podaj SSID", false);
    const body = { ssid: ssid, reconnect: reconnect };
    // niepuste pole → ustaw hasło; puste → zostaw poprzednie na urządzeniu
    if (password !== "") body.password = password;
    wifiToast("Zapisuję…", null);
    try {
      const r = await fetch(baseUrl() + "/wifi", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      const d = await r.json();
      if (!r.ok || d.ok === false) throw new Error(d.error || ("HTTP " + r.status));
      passEl.value = "";
      await refreshWifi();
      let msg = "Zapisano " + (d.ssid || ssid);
      if (d.reconnected) msg += " · IP " + (d.ip || "");
      else if (reconnect) msg += " · brak połączenia STA";
      wifiToast(msg, true);
      if (d.ip && d.reconnected) {
        const server = document.getElementById("serverInput");
        if (server) server.value = "http://" + d.ip;
      }
    } catch (err) {
      wifiToast(String(err.message || err), false);
    }
  }

  async function scanWifi() {
    const host = document.getElementById("wifiScanList");
    host.innerHTML = '<div class="empty">Skanowanie…</div>';
    wifiToast("", null);
    try {
      const r = await fetch(baseUrl() + "/wifi/scan", { cache: "no-store" });
      const d = await r.json();
      if (!r.ok || d.ok === false) throw new Error(d.error || ("HTTP " + r.status));
      const nets = d.networks || [];
      if (!nets.length) {
        host.innerHTML = '<div class="empty">Brak sieci</div>';
        return;
      }
      host.innerHTML = "";
      nets.forEach((n) => {
        const row = document.createElement("div");
        row.className = "scan-item";
        row.innerHTML =
          '<div class="name"></div><div class="rssi"></div>';
        row.querySelector(".name").textContent = n.ssid;
        row.querySelector(".rssi").textContent =
          (n.rssi != null ? n.rssi + " dBm" : "") +
          (n.channel != null ? " · ch " + n.channel : "");
        row.addEventListener("click", () => {
          document.getElementById("wifiSsid").value = n.ssid;
          document.getElementById("wifiPass").focus();
        });
        host.appendChild(row);
      });
    } catch (err) {
      host.innerHTML = '<div class="empty">Skan nieudany</div>';
      wifiToast(String(err.message || err), false);
    }
  }

  function drawMarkers(data) {
    const canvas = document.getElementById("camOverlay");
    const img = document.getElementById("camImg");
    if (!canvas || !img) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);
    const msg = document.getElementById("camMsg");
    if (!data) {
      if (msg) msg.textContent = "—";
      return;
    }
    if (msg) {
      msg.textContent =
        (data.lock ? "LOCK" : "szukam") +
        (data.msg ? " · " + data.msg : "") +
        (data.finders && data.finders.length
          ? " · finders " + data.finders.length
          : "");
    }

    function strokePoly(pts, color, width) {
      if (!pts || pts.length < 2) return;
      ctx.beginPath();
      ctx.moveTo(pts[0][0], pts[0][1]);
      for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
      ctx.closePath();
      ctx.strokeStyle = color;
      ctx.lineWidth = width;
      ctx.stroke();
    }

    function dots(pts, color) {
      if (!pts) return;
      ctx.fillStyle = color;
      pts.forEach((p) => {
        ctx.beginPath();
        ctx.arc(p[0], p[1], 4, 0, Math.PI * 2);
        ctx.fill();
      });
    }

    strokePoly(data.finders, "#3db8a0", 2);
    dots(data.finders, "#3db8a0");
    strokePoly(data.content, "#c9a227", 2);
    dots(data.content, "#c9a227");
  }

  async function camFrame() {
    const img = document.getElementById("camImg");
    if (!img) return;
    const url = baseUrl() + "/cam/frame.bmp?t=" + Date.now();
    await new Promise((resolve, reject) => {
      const done = () => {
        img.onload = null;
        img.onerror = null;
        resolve();
      };
      img.onload = done;
      img.onerror = () => {
        img.onload = null;
        img.onerror = null;
        reject(new Error("frame.bmp"));
      };
      img.src = url;
    });
  }

  async function camDetect() {
    const r = await fetch(baseUrl() + "/cam/markers", { cache: "no-store" });
    const d = await r.json();
    if (!r.ok || d.ok === false) throw new Error(d.error || ("HTTP " + r.status));
    drawMarkers(d);
    return d;
  }

  async function camTick() {
    if (camBusy) return;
    camBusy = true;
    try {
      await camFrame();
      await camDetect();
    } catch (err) {
      const msg = document.getElementById("camMsg");
      if (msg) msg.textContent = String(err.message || err);
    } finally {
      camBusy = false;
    }
  }

  function setLive(on) {
    if (camTimer) {
      clearInterval(camTimer);
      camTimer = null;
    }
    if (on) {
      camTick();
      camTimer = setInterval(camTick, 1200);
    }
  }

  function btnToast(msg, ok) {
    const el = document.getElementById("btnToast");
    if (!el) return;
    el.textContent = msg || "";
    el.className = "msg " + (ok === true ? "ok" : ok === false ? "err" : "");
  }

  async function simButton(action) {
    btnToast("…", null);
    try {
      const r = await fetch(baseUrl() + "/buttons", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action }),
      });
      const d = await r.json().catch(() => ({}));
      if (!r.ok || d.ok === false) throw new Error(d.error || "HTTP " + r.status);
      const labels = {
        prev: "B1 klik · prev",
        next: "B2 klik · next",
        wifi: "B1 long · WiFi",
        seek: "B2 long · detekcja",
      };
      btnToast(labels[action] || action, true);
      if (action === "wifi") refreshWifi().catch(() => {});
    } catch (err) {
      btnToast(String(err.message || err), false);
    }
  }

  document.getElementById("wifiRefreshBtn").addEventListener("click", refreshWifi);
  document.getElementById("wifiSaveBtn").addEventListener("click", saveWifi);
  document.getElementById("wifiScanBtn").addEventListener("click", scanWifi);
  document.getElementById("camShotBtn").addEventListener("click", () => {
    camFrame().catch((e) => {
      const msg = document.getElementById("camMsg");
      if (msg) msg.textContent = String(e.message || e);
    });
  });
  document.getElementById("camDetectBtn").addEventListener("click", () => {
    camDetect().catch((e) => {
      const msg = document.getElementById("camMsg");
      if (msg) msg.textContent = String(e.message || e);
    });
  });
  document.getElementById("camLive").addEventListener("change", (e) => {
    setLive(e.target.checked);
  });
  document.querySelectorAll("[data-btn-action]").forEach((el) => {
    el.addEventListener("click", () => simButton(el.getAttribute("data-btn-action")));
  });

  refreshWifi().then((d) => {
    if (d && d.ssid_cfg) {
      document.getElementById("wifiSsid").dataset.hadCfg = "1";
    }
  });
})();
