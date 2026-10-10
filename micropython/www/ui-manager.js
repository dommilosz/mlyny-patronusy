function showResult(message) {
  const el = document.getElementById("toast");
  el.textContent = message || "";
  el.className = "msg ok";
}

function showError(message) {
  const el = document.getElementById("toast");
  el.textContent = message || "";
  el.className = "msg err";
}

function clearMessages() {
  const el = document.getElementById("toast");
  el.textContent = "";
  el.className = "msg";
}
