function showResult(message) {
  document.getElementById("result").textContent = message;
}

function showError(message) {
  document.getElementById("error").textContent = message;
}

function clearMessages() {
  document.getElementById("result").textContent = "";
  document.getElementById("error").textContent = "";
}
