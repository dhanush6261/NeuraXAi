const chatBox = document.getElementById("chat-box");
const input = document.getElementById("message-input");
const sendBtn = document.getElementById("send-btn");
const memoryToggle = document.getElementById("memory-toggle");
const memoryKey = "neuraxai.memory";
const suggestionsKey = "neuraxai.suggestions";
const suggestionsToggle = document.getElementById("suggestions-toggle");
const kbKey = "neuraxai.use_kb";
const kbToggle = document.getElementById("kb-toggle");
const webKey = "neuraxai.use_web";
const webToggle = document.getElementById("web-toggle");
const voiceTtsKey = "neuraxai.voice_tts";
const voiceTtsToggle = document.getElementById("voice-tts-toggle");
const voiceMicBtn = document.getElementById("voice-mic-btn");
const composerPlusBtn = document.getElementById("composer-plus-btn");
const composerPlusMenu = document.getElementById("composer-plus-menu");
const modelSelect = document.getElementById("model-select");
const modelKey = "neuraxai-model";
const modelSystem = document.getElementById("model-system");
const sessionKey = "neuraxai.session";
const DEFAULT_SESSION_ID = 1; // the server refuses to delete it
const sessionList = document.getElementById("session-list");
const newChatButton = document.getElementById("new-chat-btn");
const memoryPanelButton = document.getElementById("memory-panel-btn");
const memoryPanel = document.getElementById("memory-panel");
const memoryList = document.getElementById("memory-list");
const clearMemoryButton = document.getElementById("clear-memory-btn");
const searchInput = document.getElementById("session-search-input");
const clearSearchButton = document.getElementById("clear-session-search");
const searchResults = document.getElementById("search-results");
const uploadInput = document.getElementById("upload-input");
const uploadStatus = document.getElementById("upload-status");
const pdfTableStatus = document.getElementById("pdf-table-status");
const pdfPicker = document.getElementById("pdf-picker");
const pdfPickerButton = document.getElementById("pdf-picker-btn");
const cleanPicker = document.getElementById("clean-picker");
const kbPicker = document.getElementById("kb-picker");
const kbIndexButton = document.getElementById("kb-index-btn");
const fileToolsToggle = document.getElementById("file-tools-toggle");
const fileToolsMenu = document.getElementById("file-tools-menu");
let selectedUpload = null;

function renderUploadStatus(message = "") {
  uploadStatus.replaceChildren();
  pdfTableStatus.replaceChildren();
  if (!selectedUpload) { uploadStatus.textContent = message; return; }
  const filenameLabel = document.createElement("span");
  filenameLabel.className = "upload-filename";
  filenameLabel.textContent = `File: ${selectedUpload}`;
  filenameLabel.title = selectedUpload;
  uploadStatus.append(filenameLabel);
  const remove = document.createElement("button");
  remove.type = "button";
  remove.textContent = "Remove";
  remove.addEventListener("click", async () => {
    try {
      await requestJSON(`/uploads/${encodeURIComponent(selectedUpload)}`, { method: "DELETE" });
      selectedUpload = null;
      uploadInput.value = "";
      renderUploadStatus("File removed.");
    } catch (error) { renderUploadStatus(error.message || "Could not remove file."); }
  });
  uploadStatus.append(remove);
  if (selectedUpload.toLowerCase().endsWith(".pdf")) {
    const convert = document.createElement("button");
    convert.type = "button";
    convert.textContent = "Convert PDF tables to Excel";
    convert.addEventListener("click", () => convertPdfTables(selectedUpload));
    uploadStatus.append(convert);
  }
  if (/\.(csv|xlsx)$/i.test(selectedUpload)) {
    const clean = document.createElement("button");
    clean.type = "button";
    clean.textContent = "Remove blank and duplicate rows";
    clean.addEventListener("click", () => cleanSpreadsheet(selectedUpload));
    uploadStatus.append(clean);
  }
  const indexKb = document.createElement("button");
  indexKb.type = "button";
  indexKb.textContent = "Index to KB";
  indexKb.addEventListener("click", () => indexToKnowledgeBase(selectedUpload));
  uploadStatus.append(indexKb);
}

async function indexToKnowledgeBase(filename = selectedUpload, file = null) {
  if (!filename && !file) return;
  pdfTableStatus.textContent = "Indexing to Knowledge Base…";
  try {
    if (file) {
      filename = (await uploadDocument(file)).name;
      selectedUpload = filename;
      renderUploadStatus();
    }
    const result = await requestJSON("/kb/documents", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ upload: filename })
    });
    if (kbToggle) {
      kbToggle.checked = true;
      try { localStorage.setItem(kbKey, "true"); } catch {}
    }
    pdfTableStatus.textContent = `Indexed "${result.filename}" to KB (${result.chunk_count} chunks).`;
  } catch (error) {
    pdfTableStatus.textContent = error.message || "Could not index file to KB.";
  }
}

async function cleanSpreadsheet(filename = selectedUpload, file = null) {
  if (!filename && !file) return;
  const saveResult = memoryToggle.checked;
  pdfTableStatus.textContent = "Cleaning spreadsheet…";
  try {
    if (file) filename = (await uploadDocument(file)).name;
    const result = await requestJSON("/clean", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ upload: filename, create_chat: true, memory: saveResult })
    });
    pdfTableStatus.textContent = "";
    await activateSession(result.session_id);
    if (!saveResult) {
      addMessage("[cleaned-file]" + JSON.stringify(result), "ai");
    }
  } catch (error) {
    pdfTableStatus.textContent = error.message || "Could not clean spreadsheet.";
  }
}

async function convertPdfTables(filename, file) {
  if (pdfPickerButton.disabled) return;
  pdfPickerButton.disabled = true;
  const saveResult = memoryToggle.checked;
  pdfTableStatus.textContent = "Converting PDF tables…";
  try {
    if (file) filename = (await uploadDocument(file)).name;
    const result = await requestJSON("/pdf-tables", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ upload: filename, create_chat: true, memory: saveResult })
    });
    if (!result.filename) {
      pdfTableStatus.textContent = result.message || "No tables found in this PDF.";
      return;
    }
    await activateSession(result.session_id);
    if (!saveResult) addMessage("[pdf-tables]" + JSON.stringify(result), "ai");
    pdfTableStatus.textContent = "";
  } catch (error) {
    pdfTableStatus.textContent = error.message || "Could not convert PDF tables.";
  } finally {
    pdfPickerButton.disabled = false;
  }
}

pdfPickerButton.addEventListener("click", () => pdfPicker.click());
pdfPicker.addEventListener("change", () => {
  const [file] = pdfPicker.files;
  pdfPicker.value = "";
  if (file) convertPdfTables(file.name, file);
});

if (kbIndexButton && kbPicker) {
  kbIndexButton.addEventListener("click", () => kbPicker.click());
}
if (kbPicker) {
  kbPicker.addEventListener("change", () => {
    const [file] = kbPicker.files;
    kbPicker.value = "";
    if (file) indexToKnowledgeBase(file.name, file);
  });
}
if (cleanPicker) {
  cleanPicker.addEventListener("change", () => {
    const [file] = cleanPicker.files;
    cleanPicker.value = "";
    if (file) cleanSpreadsheet(file.name, file);
  });
}

function setFileToolsMenuOpen(open) {
  if (!fileToolsMenu || !fileToolsToggle) return;
  fileToolsMenu.hidden = !open;
  fileToolsToggle.setAttribute("aria-expanded", String(open));
}

if (fileToolsToggle && fileToolsMenu) {
  fileToolsToggle.addEventListener("click", (event) => {
    event.stopPropagation();
    setFileToolsMenuOpen(fileToolsMenu.hidden);
  });

  fileToolsMenu.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-file-action]");
    if (!button) return;
    setFileToolsMenuOpen(false);
    const action = button.dataset.fileAction;
    if (action === "pdf") pdfPicker.click();
    else if (action === "clean" && cleanPicker) cleanPicker.click();
    else if (action === "kb" && kbPicker) kbPicker.click();
    else if (action === "upload") uploadInput.click();
  });

  document.addEventListener("click", (event) => {
    if (!fileToolsMenu.hidden && !event.target.closest(".file-tools-wrap")) {
      setFileToolsMenuOpen(false);
    }
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !fileToolsMenu.hidden) {
      setFileToolsMenuOpen(false);
      fileToolsToggle.focus();
    }
  });
}

async function uploadDocument(file) {
  const form = new FormData();
  form.append("file", file);
  return requestJSON("/upload", { method: "POST", body: form });
}

uploadInput.addEventListener("change", async () => {
  const [file] = uploadInput.files;
  uploadInput.value = "";
  if (!file) return;
  renderUploadStatus("Uploading…");
  try {
    const body = await uploadDocument(file);
    selectedUpload = body.name;
    renderUploadStatus();
  } catch (error) { selectedUpload = null; renderUploadStatus(error.message || "Could not upload file."); }
});

try {
  memoryToggle.checked = localStorage.getItem(memoryKey) !== "false";
  suggestionsToggle.checked = localStorage.getItem(suggestionsKey) !== "false";
  if (kbToggle) kbToggle.checked = localStorage.getItem(kbKey) === "true";
  if (webToggle) webToggle.checked = localStorage.getItem(webKey) === "true";
  if (voiceTtsToggle) voiceTtsToggle.checked = localStorage.getItem(voiceTtsKey) === "true";
} catch {
  // Keep the HTML default when storage is unavailable.
}

if (kbToggle) {
  kbToggle.addEventListener("change", () => {
    try { localStorage.setItem(kbKey, String(kbToggle.checked)); } catch {}
  });
}
if (webToggle) {
  webToggle.addEventListener("change", () => {
    try { localStorage.setItem(webKey, String(webToggle.checked)); } catch {}
  });
}
if (voiceTtsToggle) {
  voiceTtsToggle.addEventListener("change", () => {
    try { localStorage.setItem(voiceTtsKey, String(voiceTtsToggle.checked)); } catch {}
    if (!voiceTtsToggle.checked && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
  });
}

function speakReply(text) {
  if (!voiceTtsToggle?.checked || !text || !("speechSynthesis" in window)) return;
  try {
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = /[\u0C00-\u0C7F]/.test(text) ? "te-IN" : "en-US";
    window.speechSynthesis.speak(utterance);
  } catch {}
}

if (voiceMicBtn) {
  let recognition = null;
  let listening = false;
  voiceMicBtn.addEventListener("click", () => {
    const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRec) {
      if (uploadStatus) uploadStatus.textContent = "Voice input is not supported in this browser.";
      return;
    }
    if (listening && recognition) {
      recognition.stop();
      return;
    }
    recognition = new SpeechRec();
    recognition.lang = /[\u0C00-\u0C7F]/.test(input.value) ? "te-IN" : "en-US";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;
    recognition.onstart = () => {
      listening = true;
      voiceMicBtn.classList.add("listening");
      voiceMicBtn.setAttribute("aria-label", "Stop voice input");
    };
    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      if (transcript) {
        input.value = input.value ? `${input.value.trimEnd()} ${transcript}` : transcript;
        input.dispatchEvent(new Event("input"));
        input.focus();
      }
    };
    recognition.onerror = () => {
      if (uploadStatus) uploadStatus.textContent = "Could not capture voice input.";
    };
    recognition.onend = () => {
      listening = false;
      voiceMicBtn.classList.remove("listening");
      voiceMicBtn.setAttribute("aria-label", "Voice input");
    };
    recognition.start();
  });
}

if (composerPlusBtn && composerPlusMenu) {
  const closePlusMenu = () => {
    composerPlusMenu.hidden = true;
    composerPlusBtn.setAttribute("aria-expanded", "false");
  };
  composerPlusBtn.addEventListener("click", (event) => {
    event.stopPropagation();
    const opening = composerPlusMenu.hidden;
    composerPlusMenu.hidden = !opening;
    composerPlusBtn.setAttribute("aria-expanded", String(opening));
  });
  composerPlusMenu.addEventListener("click", (event) => {
    const item = event.target.closest("[data-plus-action]");
    if (!item) return;
    const action = item.dataset.plusAction;
    closePlusMenu();
    if (action === "upload") uploadInput?.click();
    else if (action === "kb") kbPicker?.click();
    else if (action === "pdf") pdfPicker?.click();
    else if (action === "clean") cleanPicker?.click();
    else if (action === "web" && webToggle) {
      webToggle.checked = !webToggle.checked;
      webToggle.dispatchEvent(new Event("change"));
    }
  });
  document.addEventListener("click", (event) => {
    if (!composerPlusMenu.hidden && !event.target.closest(".composer-plus-wrap")) {
      closePlusMenu();
    }
  });
}

const lanLockModal = document.getElementById("lan-lock-modal");
const lanLockSubtitle = document.getElementById("lan-lock-subtitle");
const lanDeviceLabel = document.getElementById("lan-device-label");
const lanPasscodeInput = document.getElementById("lan-passcode-input");
const lanLoginBtn = document.getElementById("lan-login-btn");
const lanLockError = document.getElementById("lan-lock-error");
const lanDeviceKey = "neuraxai.lan_device_id";
const lanAdminPanel = document.getElementById("lan-admin-panel");
const lanAdminSummary = document.getElementById("lan-admin-summary");
const lanRefreshBtn = document.getElementById("lan-refresh-btn");
const lanDeviceList = document.getElementById("lan-device-list");
const lanLogoutBtn = document.getElementById("lan-logout-btn");

async function refreshLanAdmin() {
  if (!lanAdminPanel || lanAdminPanel.hidden) return;
  try {
    const data = await requestJSON("/lan/devices");
    const s = data.summary || {};
    if (lanAdminSummary) {
      lanAdminSummary.textContent =
        `Online: ${s.online || 0} | Total: ${s.total || 0} | Approved: ${s.approved || 0} | Pending: ${s.pending || 0} | Suspended: ${s.suspended || 0}`;
    }
    if (!lanDeviceList) return;
    lanDeviceList.replaceChildren();
    (data.devices || []).forEach((dev) => {
      const row = document.createElement("div");
      row.className = "lan-device-row";
      const info = document.createElement("div");
      const presence = dev.online
        ? "🟢 Online"
        : dev.logged_in === false
          ? "⚫ Offline (Logged out)"
          : "⚫ Offline";
      info.textContent = `${dev.label} (${dev.ip}) · ${presence} · ${dev.status}`;
      const actions = document.createElement("div");
      actions.className = "lan-device-actions";
      if (dev.status !== "approved") {
        const approveBtn = document.createElement("button");
        approveBtn.type = "button";
        approveBtn.textContent = "Approve";
        approveBtn.addEventListener("click", async () => {
          await fetch(`/lan/devices/${encodeURIComponent(dev.id)}/approve`, { method: "POST" });
          await refreshLanAdmin();
        });
        actions.append(approveBtn);
      }
      if (dev.status === "approved" || dev.status === "pending") {
        const suspendBtn = document.createElement("button");
        suspendBtn.type = "button";
        suspendBtn.textContent = "Suspend";
        suspendBtn.addEventListener("click", async () => {
          await fetch(`/lan/devices/${encodeURIComponent(dev.id)}/suspend`, { method: "POST" });
          await refreshLanAdmin();
        });
        actions.append(suspendBtn);
      }
      const delBtn = document.createElement("button");
      delBtn.type = "button";
      delBtn.textContent = "Remove";
      delBtn.addEventListener("click", async () => {
        await fetch(`/lan/devices/${encodeURIComponent(dev.id)}`, { method: "DELETE" });
        await refreshLanAdmin();
      });
      actions.append(delBtn);
      row.append(info, actions);
      lanDeviceList.append(row);
    });
  } catch {}
}

if (lanRefreshBtn) {
  lanRefreshBtn.addEventListener("click", () => { void refreshLanAdmin(); });
}

if (lanLogoutBtn) {
  lanLogoutBtn.addEventListener("click", async () => {
    try {
      await fetch("/lan/logout", { method: "POST" });
    } catch {}
    window.location.reload();
  });
}

async function checkLanAccess() {
  if (!lanLockModal) return;
  try {
    const res = await fetch("/lan/status");
    if (!res.ok) return;
    const status = await res.json();
    if (lanLogoutBtn) {
      lanLogoutBtn.hidden = !(status.lan_mode && !status.is_host && status.authenticated);
    }
    if (status.lan_mode && !status.is_host && status.authenticated && !window._lanHeartbeatTimer) {
      window._lanHeartbeatTimer = setInterval(() => {
        fetch("/lan/status").catch(() => {});
      }, 20000);
    }
    window._lanStatus = status;
    if (lanAdminPanel) {
      const isAdminRole = (window._currentUserRole || "admin") === "admin";
      lanAdminPanel.hidden = !(status.lan_mode && status.is_host && isAdminRole);
      if (!lanAdminPanel.hidden) {
        void refreshLanAdmin();
        if (!window._lanAdminTimer) {
          window._lanAdminTimer = setInterval(() => {
            if (lanAdminPanel && !lanAdminPanel.hidden) void refreshLanAdmin();
          }, 5000);
        }
      }
    }
    if (!status.lan_mode || (status.authenticated && status.approved)) {
      lanLockModal.hidden = true;
      return;
    }
    lanLockModal.hidden = false;
    if (status.authenticated && !status.approved && lanLockSubtitle) {
      lanLockSubtitle.textContent = "Passcode accepted. Waiting for Host PC owner approval…";
    }
  } catch {}
}

if (lanLoginBtn) {
  lanLoginBtn.addEventListener("click", async () => {
    if (lanLockError) lanLockError.textContent = "";
    let savedId = "";
    try { savedId = localStorage.getItem(lanDeviceKey) || ""; } catch {}
    try {
      const res = await fetch("/lan/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          passcode: lanPasscodeInput?.value || "",
          label: lanDeviceLabel?.value || "Office Browser",
          device_id: savedId || undefined,
        }),
      });
      const payload = await res.json();
      if (!res.ok) {
        if (lanLockError) lanLockError.textContent = payload.error || "Access denied.";
        return;
      }
      if (payload.device?.id) {
        try { localStorage.setItem(lanDeviceKey, payload.device.id); } catch {}
      }
      if (payload.approved) {
        lanLockModal.hidden = true;
        window.location.reload();
      } else if (lanLockSubtitle) {
        lanLockSubtitle.textContent = `Request sent (${payload.device?.id || ""}). Ask the Host PC owner to approve your device.`;
      }
    } catch {
      if (lanLockError) lanLockError.textContent = "Could not reach Host PC.";
    }
  });
}
void checkLanAccess();

const setupWizard = document.getElementById("setup-wizard");
const setupPullCmd = document.getElementById("setup-pull-cmd");
const setupRecheckBtn = document.getElementById("setup-recheck-btn");
const setupDismissBtn = document.getElementById("setup-dismiss-btn");

async function checkSetupStatus() {
  if (!setupWizard) return;
  try {
    if (sessionStorage.getItem("neuraxai.setup_dismissed") === "true") return;
  } catch {}
  try {
    const res = await fetch("/setup/status");
    if (!res.ok) return;
    const data = await res.json();
    if (setupPullCmd && data.recommended_tiny_model) {
      setupPullCmd.textContent = `ollama pull ${data.recommended_tiny_model}`;
    }
    setupWizard.hidden = !data.needs_setup;
  } catch {}
}

if (setupDismissBtn && setupWizard) {
  setupDismissBtn.addEventListener("click", () => {
    setupWizard.hidden = true;
    try { sessionStorage.setItem("neuraxai.setup_dismissed", "true"); } catch {}
  });
}

if (setupRecheckBtn) {
  setupRecheckBtn.addEventListener("click", async () => {
    await checkSetupStatus();
    if (typeof loadModels === "function") await loadModels();
  });
}

void checkSetupStatus();

const powerToolsBtn = document.getElementById("power-tools-btn");
const powerToolsModal = document.getElementById("power-tools-modal");
const powerToolsClose = document.getElementById("power-tools-close");
const safetyKillStatus = document.getElementById("safety-kill-status");
const emergencyStopBtn = document.getElementById("emergency-stop-btn");
const safetyResumeBtn = document.getElementById("safety-resume-btn");
const invoiceUploadBtn = document.getElementById("invoice-upload-btn");
const invoicePicker = document.getElementById("invoice-picker");
const invoiceResult = document.getElementById("invoice-result");
const batchAction = document.getElementById("batch-action");
const batchUploadBtn = document.getElementById("batch-upload-btn");
const batchPicker = document.getElementById("batch-picker");
const batchResult = document.getElementById("batch-result");
const cloudStatusText = document.getElementById("cloud-status-text");
const sidebarToggleBtn = document.getElementById("sidebar-toggle-btn");
const sidebarBackdrop = document.getElementById("sidebar-backdrop");
const sessionSidebar = document.querySelector(".session-sidebar");

function setSidebarOpen(open) {
  if (!sessionSidebar) return;
  sessionSidebar.classList.toggle("open", open);
  if (sidebarBackdrop) sidebarBackdrop.hidden = !open;
  if (sidebarToggleBtn) sidebarToggleBtn.setAttribute("aria-expanded", String(open));
}

if (sidebarToggleBtn) {
  sidebarToggleBtn.addEventListener("click", () => {
    setSidebarOpen(!sessionSidebar?.classList.contains("open"));
  });
}
if (sidebarBackdrop) {
  sidebarBackdrop.addEventListener("click", () => setSidebarOpen(false));
}
if (sessionSidebar) {
  sessionSidebar.addEventListener("click", (event) => {
    if (window.innerWidth <= 768 && event.target.closest(".session-select, #new-chat-btn")) {
      setSidebarOpen(false);
    }
  });
}

async function refreshPowerTools() {
  try {
    const safety = await requestJSON("/safety/status");
    if (safetyKillStatus) {
      const ks = safety.kill_switch || {};
      safetyKillStatus.textContent = ks.active
        ? `ACTIVE (${ks.reason || "stopped"}) — tools blocked`
        : "Normal (tools allowed)";
    }
  } catch {}
  try {
    const hybrid = await requestJSON("/hybrid/status");
    if (cloudStatusText) {
      cloudStatusText.textContent = hybrid.cloud_enabled
        ? `Enabled (${hybrid.cloud_model}, key: ${hybrid.masked_key || "missing"})`
        : "Disabled (local-only default; set NEURAXAI_CLOUD_ENABLED=true)";
    }
  } catch {}
}

if (powerToolsBtn && powerToolsModal) {
  powerToolsBtn.addEventListener("click", () => {
    powerToolsModal.hidden = false;
    void refreshPowerTools();
  });
}
if (powerToolsClose && powerToolsModal) {
  powerToolsClose.addEventListener("click", () => { powerToolsModal.hidden = true; });
}
if (emergencyStopBtn) {
  emergencyStopBtn.addEventListener("click", async () => {
    await fetch("/safety/emergency-stop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reason: "UI emergency stop" }),
    });
    await refreshPowerTools();
  });
}
if (safetyResumeBtn) {
  safetyResumeBtn.addEventListener("click", async () => {
    await fetch("/safety/resume", { method: "POST" });
    await refreshPowerTools();
  });
}
if (invoiceUploadBtn && invoicePicker) {
  invoiceUploadBtn.addEventListener("click", () => { invoicePicker.click(); });
  invoicePicker.addEventListener("change", async () => {
    const file = invoicePicker.files?.[0];
    invoicePicker.value = "";
    if (!file) return;
    if (invoiceResult) invoiceResult.textContent = "Extracting invoice…";
    try {
      const form = new FormData();
      form.append("file", file);
      const up = await fetch("/upload", { method: "POST", body: form });
      const upData = await up.json();
      if (!up.ok) throw new Error(upData.error || "Upload failed");
      const res = await requestJSON("/invoice/extract", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ upload: upData.name }),
      });
      if (invoiceResult) {
        invoiceResult.replaceChildren();
        const text = document.createTextNode(
          `Invoice #${res.invoice?.invoice_number || "-"} | Total: ${res.invoice?.total || "-"} `
        );
        const link = document.createElement("a");
        link.href = res.download_url;
        link.textContent = "Download XLSX";
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        invoiceResult.append(text, link);
      }
    } catch (err) {
      if (invoiceResult) invoiceResult.textContent = err.message || "Invoice extraction failed";
    }
  });
}
if (batchUploadBtn && batchPicker) {
  batchUploadBtn.addEventListener("click", () => { batchPicker.click(); });
  batchPicker.addEventListener("change", async () => {
    const files = Array.from(batchPicker.files || []).slice(0, 20);
    batchPicker.value = "";
    if (!files.length) return;
    if (batchResult) batchResult.textContent = `Uploading ${files.length} file(s)…`;
    try {
      const uploaded = [];
      for (const file of files) {
        const form = new FormData();
        form.append("file", file);
        const up = await fetch("/upload", { method: "POST", body: form });
        const upData = await up.json();
        if (!up.ok) throw new Error(upData.error || `Upload failed for ${file.name}`);
        uploaded.push(upData.name);
      }
      const summary = await requestJSON("/batch/process", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ uploads: uploaded, action: batchAction?.value || "extract" }),
      });
      if (batchResult) {
        batchResult.textContent = `Done (${summary.action}): ${summary.succeeded}/${summary.total} succeeded, ${summary.failed} failed.`;
      }
    } catch (err) {
      if (batchResult) batchResult.textContent = err.message || "Batch failed";
    }
  });
}

function removeSuggestionChips() {
  document.querySelectorAll(".memory-suggestion").forEach((chip) => chip.remove());
}

memoryToggle.addEventListener("change", () => {
  try { localStorage.setItem(memoryKey, String(memoryToggle.checked)); } catch {}
  if (!memoryToggle.checked) removeSuggestionChips();
});
suggestionsToggle.addEventListener("change", () => {
  try { localStorage.setItem(suggestionsKey, String(suggestionsToggle.checked)); } catch {}
  if (!suggestionsToggle.checked) removeSuggestionChips();
});

async function showSuggestions(message, reply, parent) {
  if (!memoryToggle.checked || !suggestionsToggle.checked || !reply) return;
  try {
    const { suggestions } = await requestJSON("/suggestions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, reply, memory: true })
    });
    suggestions.forEach((suggestion) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "memory-suggestion";
      chip.textContent = "Save to memory: " + suggestion.category + " — " + suggestion.value;
      chip.addEventListener("click", async () => {
        chip.disabled = true;
        try {
          await requestJSON("/suggestions/approve", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ ...suggestion, memory: memoryToggle.checked })
          });
          chip.remove();
          if (!memoryPanel.hidden) await refreshMemoryPanel();
        } catch (error) {
          chip.textContent = `Not saved: ${error.message || "try again"} (${suggestion.category} — ${suggestion.value})`;
          chip.disabled = false;
        }
      });
      parent.append(chip);
    });
  } catch {
    // Suggestions are optional and must never interrupt chat.
  }
}

/* ---------- Global state ---------- */
let controller = null;
let isGenerating = false;
let shouldAutoScroll = true;
let activeSessionId = null;
let isCreatingSession = false;
const generatingSessions = new Map();

async function requestJSON(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.error || "The session request failed.");
  }
  return response.status === 204 ? null : response.json();
}

function rememberSession(sessionId) {
  activeSessionId = sessionId;
  try {
    localStorage.setItem(sessionKey, String(sessionId));
  } catch {
    // The session still works for this page load.
  }
}

function renderSessions(sessions) {
  sessionList.replaceChildren();
  sessions.forEach((session) => {
    const row = document.createElement("div");
    row.className = "session-row";

    const select = document.createElement("button");
    select.type = "button";
    select.className = "session-select";
    select.textContent = session.title;
    select.classList.toggle("active", session.id === activeSessionId);
    select.classList.toggle("generating", generatingSessions.has(session.id));
    select.addEventListener("click", () => activateSession(session.id));

    row.append(select);
    if (session.id !== DEFAULT_SESSION_ID) {
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "session-delete";
      remove.textContent = "×";
      remove.title = "Delete chat";
      remove.setAttribute("aria-label", `Delete ${session.title}`);
      // A streamed reply saves into this session when it completes.
      remove.disabled = isCreatingSession || generatingSessions.has(session.id);
      remove.addEventListener("click", () => removeSession(session.id));
      row.append(remove);
    }
    sessionList.append(row);
  });
}

async function refreshSessions() {
  const data = await requestJSON("/sessions");
  renderSessions(data.sessions);
  return data.sessions;
}

async function activateSession(sessionId) {
  const data = await requestJSON(`/sessions/${sessionId}/messages`);
  rememberSession(sessionId);
  chatBox.replaceChildren();
  data.messages.forEach((message) => addMessage(message.content, message.role === "user" ? "user" : "ai"));
  const generation = generatingSessions.get(sessionId);
  if (generation) {
    addMessage(generation.message, "user");
    const inFlightReply = addMessage("", "ai");
    generation.container = inFlightReply;
    renderReply(inFlightReply, generation.text);
  }
  shouldAutoScroll = true;
  scrollBottom(true);
  await refreshSessions();
}

async function createNewSession() {
  if (isCreatingSession) return;
  isCreatingSession = true;
  newChatButton.disabled = true;
  try {
    const session = await requestJSON("/sessions", { method: "POST" });
    await activateSession(session.id);
  } finally {
    isCreatingSession = false;
    newChatButton.disabled = false;
    await refreshSessions();
  }
}

async function removeSession(sessionId) {
  await requestJSON(`/sessions/${sessionId}`, { method: "DELETE" });
  const sessions = await refreshSessions();
  if (sessionId === activeSessionId) {
    if (sessions.length) {
      await activateSession(sessions[0].id);
    } else {
      await createNewSession();
    }
  }
}

async function initializeSessions() {
  try {
    const sessions = await refreshSessions();
    const saved = Number(localStorage.getItem(sessionKey));
    const selected = sessions.find((session) => session.id === saved) || sessions[0];
    if (selected) {
      await activateSession(selected.id);
    } else {
      await createNewSession();
    }
  } catch {
    chatBox.textContent = "Could not load chat sessions. Refresh and try again.";
  }
}



function appendHighlightedSnippet(parent, snippet) {
  const parts = snippet.split(/(<\/?mark>)/);
  let highlighted = false;
  parts.forEach((part) => {
    if (part === "<mark>") highlighted = true;
    else if (part === "</mark>") highlighted = false;
    else if (part) {
      const node = highlighted ? document.createElement("mark") : document.createTextNode(part);
      if (highlighted) node.textContent = part;
      parent.append(node);
    }
  });
}

let searchTimer = null;
let latestSearch = 0;

function updateSearchClearButton() {
  clearSearchButton.hidden = !searchInput.value;
}

function clearSessionSearch() {
  clearTimeout(searchTimer);
  latestSearch += 1;
  searchInput.value = "";
  searchResults.replaceChildren();
  searchResults.hidden = true;
  updateSearchClearButton();
}

async function searchSessions() {
  const query = searchInput.value.trim();
  // Replies can arrive out of order; only the newest search may show results.
  const searchId = ++latestSearch;
  searchResults.replaceChildren();
  searchResults.hidden = !query;
  if (!query) return;

  try {
    const { results } = await requestJSON(`/search?q=${encodeURIComponent(query)}`);
    if (searchId !== latestSearch) return;
    if (!results.length) {
      searchResults.textContent = "No matching messages.";
      return;
    }
    results.forEach((result) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "search-result";
      const title = document.createElement("strong");
      title.textContent = result.title;
      const snippet = document.createElement("span");
      appendHighlightedSnippet(snippet, result.snippet);
      button.append(title, snippet);
      button.addEventListener("click", async () => {
        clearSessionSearch();
        await activateSession(result.session_id);
      });
      searchResults.append(button);
    });
  } catch {
    if (searchId !== latestSearch) return;
    searchResults.textContent = "Search is unavailable.";
  }
}

// Wait for a short pause in typing instead of searching on every keystroke.
searchInput.addEventListener("input", () => {
  updateSearchClearButton();
  clearTimeout(searchTimer);
  searchTimer = setTimeout(searchSessions, 200);
});

clearSearchButton.addEventListener("click", () => {
  clearSessionSearch();
  searchInput.focus();
});

async function initializeModels() {
  try {
    const { models } = await requestJSON("/models");
    let remembered = null;
    try { remembered = localStorage.getItem(modelKey); } catch {}
    modelSelect.replaceChildren();
    models.forEach((model) => {
      const option = document.createElement("option");
      option.value = model.name;
      option.textContent = model.name + " — " + model.purpose;
      modelSelect.append(option);
    });
    if (remembered && models.some((model) => model.name === remembered)) modelSelect.value = remembered;
    modelSelect.disabled = models.length === 0;
  } catch {
    modelSelect.replaceChildren(new Option("Models unavailable", ""));
    modelSelect.disabled = true;
  }
}
modelSelect.addEventListener("change", () => {
  try { localStorage.setItem(modelKey, modelSelect.value); } catch {}
});

async function initializeSystem() {
  try {
    const { hardware, models } = await requestJSON("/system");
    const slow = models.filter((model) => model.may_be_slow).map((model) => model.name);
    modelSystem.textContent = `System: ${hardware.cpu_cores} cores, ${hardware.ram_gb} GB RAM, ${hardware.accelerator}`
      + (slow.length ? ` · May be slow: ${slow.join(", ")}` : "");
    modelSystem.hidden = false;
  } catch {
    modelSystem.hidden = true;
  }
}

/* ---------- Detect manual scroll ---------- */
chatBox.addEventListener("scroll", () => {
  const nearBottom =
    chatBox.scrollHeight - chatBox.scrollTop - chatBox.clientHeight < 80;
  shouldAutoScroll = nearBottom;
});

/* ---------- Utils ---------- */
function scrollBottom(force = false) {
  if (force || shouldAutoScroll) {
    chatBox.scrollTop = chatBox.scrollHeight;
  }
}

/* ---------- Auto-grow textarea ---------- */
input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = Math.min(input.scrollHeight, 200) + "px";
});

/* ---------- Button state ---------- */
function setButtonState(state) {
  const stopping = state === "stop";
  const label = stopping ? "Stop generating" : "Send message";
  sendBtn.textContent = stopping ? "⏹" : "➤";
  sendBtn.style.background = stopping ? "#ef4444" : "";
  sendBtn.setAttribute("aria-label", label);
  sendBtn.title = label;
}

/* ---------- AI reply renderer ---------- */
function renderReply(container, text) {
  function appendInline(parent, value) {
    const parts = value.split("**");
    if (parts.length % 2 === 0) {
      const unclosed = parts.pop();
      parts[parts.length - 1] += `**${unclosed}`;
    }

    parts.forEach((part, index) => {
      if (index % 2 === 0) {
        if (part) parent.append(part);
      } else {
        const strong = document.createElement("strong");
        strong.textContent = part;
        parent.append(strong);
      }
    });
  }

  function appendProse(prose, afterCode, beforeCode) {
    const lines = prose.split("\n");
    if (afterCode && lines[0] === "") lines.shift();
    if (beforeCode && lines[lines.length - 1] === "") lines.pop();

    let textLines = [];
    let list = null;

    for (const line of lines) {
      const bullet = line.match(/^\s*[-*]\s+(.*)$/);
      if (!bullet) {
        list = null;
        textLines.push(line);
        continue;
      }

      if (!list) {
        appendInline(container, textLines.join("\n"));
        textLines = [];
        list = document.createElement("ul");
        container.append(list);
      }

      const item = document.createElement("li");
      appendInline(item, bullet[1]);
      list.append(item);
    }

    appendInline(container, textLines.join("\n"));
  }

  function appendCode(fence) {
    const newline = fence.indexOf("\n");
    const language = (newline === -1 ? fence : fence.slice(0, newline)).trim();
    const code = newline === -1 ? "" : fence.slice(newline + 1).replace(/\n$/, "");

    const block = document.createElement("div");
    block.className = "code-block";
    const header = document.createElement("div");
    header.className = "code-header";
    const label = document.createElement("span");
    label.className = "code-lang";
    label.textContent = language || "code";
    const copy = document.createElement("button");
    copy.className = "copy-btn";
    copy.type = "button";
    copy.textContent = "Copy";
    let resetCopyLabel;
    copy.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(code);
        copy.textContent = "Copied!";
      } catch {
        copy.textContent = "Copy failed";
      }
      clearTimeout(resetCopyLabel);
      resetCopyLabel = setTimeout(() => (copy.textContent = "Copy"), 1500);
    });

    const pre = document.createElement("pre");
    const codeElement = document.createElement("code");
    codeElement.textContent = code;
    pre.append(codeElement);
    header.append(label, copy);
    block.append(header, pre);
    container.append(block);
  }

  // ponytail: Re-render the full reply per streamed chunk. Switch to incremental rendering if long replies lag.
  container.replaceChildren();
  const parts = text.split("```");
  parts.forEach((part, index) => {
    if (index % 2 === 0) {
      appendProse(part, index > 0, index < parts.length - 1);
    } else {
      appendCode(part);
    }
  });
}

/* ---------- Message creator ---------- */
function addMessage(text, cls) {
  const div = document.createElement("div");
  div.className = "message " + cls;

  if (cls === "ai" && text.startsWith("[cleaned-file]")) {
    try {
      const result = JSON.parse(text.slice("[cleaned-file]".length));
      if (typeof result.filename !== "string" || !result.report) throw new Error("Invalid result");
      div.textContent = `Cleaning complete. ${result.report.empty_rows_removed} blank and ${result.report.duplicate_rows_removed} duplicate rows removed.`;
      const link = document.createElement("a");
      link.href = `/outputs/${encodeURIComponent(result.filename)}`;
      link.textContent = "Download cleaned file";
      link.download = result.filename;
      div.append(document.createElement("br"), link);
      if (result.filename.toLowerCase().endsWith(".csv")) {
        const hint = document.createElement("p");
        hint.textContent = "Open the downloaded CSV with Excel, WPS Spreadsheet, or Notepad.";
        div.append(hint);
      }
    } catch {
      div.textContent = "Could not display the cleaning result.";
    }
  } else if (cls === "ai" && text.startsWith("[pdf-tables]")) {
    try {
      const result = JSON.parse(text.slice("[pdf-tables]".length));
      if (!/^[\w .-]+-tables-[a-f0-9]{32}\.xlsx$/i.test(result.filename)) throw new Error();
      div.textContent = result.tables.map(table => `${table.sheet}: ${table.rows} rows`).join(", ");
      const link = document.createElement("a");
      link.href = `/outputs/${encodeURIComponent(result.filename)}`;
      link.download = result.filename;
      link.textContent = "Download Excel workbook";
      const remove = document.createElement("button");
      remove.type = "button";
      remove.textContent = "Delete Excel file";
      const status = document.createElement("span");
      const showDeleted = () => {
        link.remove();
        remove.remove();
        status.textContent = "Workbook deleted.";
      };
      remove.addEventListener("click", async () => {
        try {
          await requestJSON(link.href, { method: "DELETE" });
          showDeleted();
        } catch (error) { status.textContent = error.message; }
      });
      div.append(document.createElement("br"), link, " ", remove, status);
      fetch(link.href, { method: "HEAD" }).then(response => {
        if (response.status === 404) showDeleted();
      }).catch(() => {});
    } catch {
      div.textContent = "Could not display the PDF conversion result.";
    }
  } else if (cls === "ai") {
    renderReply(div, text);
  } else {
    div.textContent = text;
  }

  chatBox.appendChild(div);
  scrollBottom(true);
  return div;
}

/* ---------- Send / Stop ---------- */
async function sendMessage() {
  const msg = input.value.trim();
  if (!msg) return;

  addMessage(msg, "user");
  input.value = "";
  input.style.height = "auto";

  const aiDiv = addMessage("", "ai");

  const myController = new AbortController();
  const requestSessionId = activeSessionId || DEFAULT_SESSION_ID;
  const generation = { message: msg, text: "", container: aiDiv };
  generatingSessions.set(requestSessionId, generation);
  controller = myController;
  isGenerating = true;
  void refreshSessions();
  setButtonState("stop");

  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: msg,
        memory: memoryToggle.checked,
        ...(kbToggle?.checked ? { use_kb: true } : {}),
        ...(webToggle?.checked ? { use_web: true } : {}),
        // Until the model list loads (or if it can't), let the server use its default model.
        ...(!modelSelect.disabled && modelSelect.value ? { model: modelSelect.value } : {}),
        // Before sessions load, let the server use its default chat.
        ...(activeSessionId === null ? {} : { session_id: activeSessionId }),
        ...(selectedUpload ? { upload: selectedUpload } : {})
      }),
      signal: myController.signal
    });

    const fallbackModel = response.headers.get("X-NeuraXAi-Fallback-Model");
    if (fallbackModel) {
      addMessage(`Primary model was unavailable. Answering with fallback model: ${fallbackModel}.`, "notice");
    }

    if (!response.ok) {
      let message = response.statusText || "The chat request failed.";
      try {
        const error = await response.json();
        if (typeof error?.error === "string") {
          message = error.error;
        }
      } catch (err) {
        if (err.name === "AbortError") throw err;
      }
      aiDiv.classList.add("error");
      aiDiv.textContent = message;
      return;
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let fullText = "";

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      fullText += decoder.decode(value, { stream: true });
      generation.text = fullText;
      renderReply(generation.container, fullText);
      if (activeSessionId === requestSessionId) scrollBottom();
    }
    fullText += decoder.decode();
    generation.text = fullText;
    renderReply(generation.container, fullText);
    void showSuggestions(msg, fullText, aiDiv);
    speakReply(fullText);
  } catch (err) {
    if (err.name === "AbortError") {
      const note = document.createElement("div");
      note.className = "stopped-note";
      note.textContent = "Generation stopped";
      generation.container.append(note);
      if (activeSessionId === requestSessionId) scrollBottom();
    } else {
      generation.container.classList.add("error");
      generation.container.textContent = "Could not complete the chat request. Try again.";
    }
  } finally {
    if (controller === myController) {
      controller = null;
      isGenerating = false;
      setButtonState("send");
      generatingSessions.delete(requestSessionId);
      await refreshSessions();
    }
  }
}



async function refreshMemoryPanel() {
  const { facts } = await requestJSON("/facts");
  memoryList.replaceChildren();
  if (!facts.length) {
    memoryList.textContent = "No saved memories.";
    return;
  }
  facts.forEach((fact) => {
    const row = document.createElement("div");
    row.className = "memory-row";
    const label = document.createElement("span");
    label.textContent = `${fact.category}: ${fact.value}`;
    const edit = document.createElement("button");
    edit.type = "button";
    edit.textContent = "Edit";
    edit.addEventListener("click", async () => {
      const value = window.prompt(`Edit ${fact.category}`, fact.value);
      if (value === null) return;
      try {
        await requestJSON("/facts", {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ category: fact.category, previous_value: fact.value, value })
        });
      } catch (error) {
        window.alert(`Not saved: ${error.message || "try again."}`);
      }
      await refreshMemoryPanel();
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "Delete";
    remove.addEventListener("click", async () => {
      try {
        await requestJSON("/facts", {
          method: "DELETE",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(fact)
        });
      } catch (error) {
        window.alert(`Not deleted: ${error.message || "try again."}`);
      }
      await refreshMemoryPanel();
    });
    row.append(label, edit, remove);
    memoryList.append(row);
  });
}

memoryPanelButton.addEventListener("click", async () => {
  memoryPanel.hidden = !memoryPanel.hidden;
  if (!memoryPanel.hidden) await refreshMemoryPanel();
});

clearMemoryButton.addEventListener("click", async () => {
  if (!window.confirm(
    "Delete every saved fact and chat, including the old memory.json backups from the upgrade? This cannot be undone."
  )) return;
  try {
    await requestJSON("/memory", { method: "DELETE" });
  } catch (error) {
    window.alert(`Memory was not fully deleted: ${error.message || "try again."}`);
  }
  await refreshMemoryPanel();
  await initializeSessions();
});



function downloadMemory() {
  window.location.assign("/memory/export");
}

function importMemory() {
  const picker = document.createElement("input");
  picker.type = "file";
  picker.accept = "application/json";
  picker.addEventListener("change", async () => {
    const [file] = picker.files;
    if (!file) return;
    try {
      const backup = JSON.parse(await file.text());
      const preview = await requestJSON("/memory/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ backup, mode: "preview" })
      });
      const summary = `Backup contains ${preview.facts} facts, ${preview.sessions} chats, and ${preview.messages} messages.`;
      if (!window.confirm(`${summary}\n\nImport this backup?`)) return;
      const merge = window.confirm(
        "Press OK to merge it into your current memory.\nPress Cancel to replace all current memory instead."
      );
      if (!merge && !window.confirm("Replace will delete all current memory first. Continue?")) return;
      await requestJSON("/memory/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ backup, mode: merge ? "merge" : "replace" })
      });
      await refreshMemoryPanel();
      await initializeSessions();
    } catch (error) {
      window.alert(error.message || "Could not import this backup.");
    }
  });
  picker.click();
}

const exportMemoryButton = document.createElement("button");
exportMemoryButton.type = "button";
exportMemoryButton.id = "export-memory-btn";
exportMemoryButton.textContent = "Export memory";
exportMemoryButton.addEventListener("click", downloadMemory);
clearMemoryButton.before(exportMemoryButton);

const importMemoryButton = document.createElement("button");
importMemoryButton.type = "button";
importMemoryButton.id = "import-memory-btn";
importMemoryButton.textContent = "Import memory";
importMemoryButton.addEventListener("click", importMemory);
clearMemoryButton.before(importMemoryButton);

/* ---------- Events ---------- */
setButtonState("send");
newChatButton.addEventListener("click", () => createNewSession());
initializeSessions();
initializeModels();
initializeSystem();

/* ---------- Multi-User Account & Admin UI ---------- */
const accountBadge = document.getElementById("account-badge");
const accountLoginOpenBtn = document.getElementById("account-login-open-btn");
const accountChangePwBtn = document.getElementById("account-change-pw-btn");
const accountLogoutBtn = document.getElementById("account-logout-btn");
const accountLoginModal = document.getElementById("account-login-modal");
const authUsernameInput = document.getElementById("auth-username-input");
const authPasswordInput = document.getElementById("auth-password-input");
const authLoginSubmitBtn = document.getElementById("auth-login-submit-btn");
const authLoginCancelBtn = document.getElementById("auth-login-cancel-btn");
const authLoginError = document.getElementById("auth-login-error");
const authForgotBtn = document.getElementById("auth-forgot-btn");
const authForgotHelp = document.getElementById("auth-forgot-help");
const forgotUsernameInput = document.getElementById("forgot-username-input");
const forgotPasscodeWrap = document.getElementById("forgot-passcode-wrap");
const forgotPasscodeInput = document.getElementById("forgot-passcode-input");
const forgotNewPwInput = document.getElementById("forgot-new-pw-input");
const forgotResetSubmitBtn = document.getElementById("forgot-reset-submit-btn");
const forgotResetStatus = document.getElementById("forgot-reset-status");
const changePasswordModal = document.getElementById("change-password-modal");
const changeCurrentPwInput = document.getElementById("change-current-pw");
const changeNewPwInput = document.getElementById("change-new-pw");
const changePwSubmitBtn = document.getElementById("change-pw-submit-btn");
const changePwCancelBtn = document.getElementById("change-pw-cancel-btn");
const changePwStatus = document.getElementById("change-pw-status");
const adminUsersList = document.getElementById("admin-users-list");
const adminUsersStatus = document.getElementById("admin-users-status");
const newUserNameInput = document.getElementById("new-user-name");
const newUserPassInput = document.getElementById("new-user-pass");
const newUserRoleSelect = document.getElementById("new-user-role");
const createUserBtn = document.getElementById("create-user-btn");

async function refreshAdminUsers() {
  if (!adminUsersList) return;
  try {
    const res = await fetch("/auth/users");
    if (!res.ok) return;
    const data = await res.json();
    adminUsersList.replaceChildren();
    (data.users || []).filter((user) => user.id !== 1).forEach((user) => {
      const row = document.createElement("div");
      row.className = "lan-device-row";
      const label = document.createElement("span");
      const statusText = user.active ? "active" : "suspended";
      label.textContent = `${user.username} (${user.role}) — ${statusText}`;
      row.appendChild(label);
      const actions = document.createElement("div");
      actions.className = "lan-device-actions";
      const toggleBtn = document.createElement("button");
      toggleBtn.type = "button";
      toggleBtn.textContent = user.active ? "Suspend" : "Activate";
      toggleBtn.addEventListener("click", async () => {
        await fetch(`/auth/users/${user.id}/active`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ active: !user.active }),
        });
        await refreshAdminUsers();
      });
      actions.appendChild(toggleBtn);
      row.appendChild(actions);
      adminUsersList.appendChild(row);
    });
  } catch {}
}

async function refreshAuthState() {
  try {
    const res = await fetch("/auth/me");
    if (!res.ok) return;
    const data = await res.json();
    const user = data.user || { id: 1, username: "owner", role: "admin" };
    window._currentUserRole = user.role || "member";
    if (accountBadge) {
      accountBadge.textContent = `👤 ${user.username} (${user.role})`;
    }
    if (accountLogoutBtn) {
      accountLogoutBtn.hidden = !data.authenticated;
    }
    if (accountChangePwBtn) {
      accountChangePwBtn.hidden = !(data.authenticated && user.id !== 1);
    }
    if (lanAdminPanel) {
      const lanSt = window._lanStatus;
      lanAdminPanel.hidden = !(lanSt && lanSt.lan_mode && lanSt.is_host && window._currentUserRole === "admin");
    }
    if (user.role === "admin") {
      await refreshAdminUsers();
    }
  } catch {}
}

async function submitAccountLogin() {
  if (!authUsernameInput || !authPasswordInput) return;
  if (authLoginError) authLoginError.textContent = "";
  const username = authUsernameInput.value.trim();
  const password = authPasswordInput.value;
  if (!username || !password) {
    if (authLoginError) authLoginError.textContent = "Username and password are required.";
    return;
  }
  try {
    const res = await fetch("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (authLoginError) authLoginError.textContent = data.error || "Sign in failed.";
      return;
    }
    window.location.reload();
  } catch {
    if (authLoginError) authLoginError.textContent = "Network error while signing in.";
  }
}

if (accountLoginOpenBtn && accountLoginModal) {
  accountLoginOpenBtn.addEventListener("click", () => {
    if (authLoginError) authLoginError.textContent = "";
    accountLoginModal.hidden = false;
    if (authUsernameInput) authUsernameInput.focus();
  });
}

if (authLoginCancelBtn && accountLoginModal) {
  authLoginCancelBtn.addEventListener("click", () => {
    accountLoginModal.hidden = true;
  });
}

if (authForgotBtn && authForgotHelp) {
  authForgotBtn.addEventListener("click", () => {
    authForgotHelp.hidden = !authForgotHelp.hidden;
    if (!authForgotHelp.hidden && forgotPasscodeWrap) {
      const lanSt = window._lanStatus;
      forgotPasscodeWrap.hidden = !(lanSt && lanSt.lan_mode && !lanSt.is_host);
    }
  });
}

if (forgotResetSubmitBtn) {
  forgotResetSubmitBtn.addEventListener("click", async () => {
    if (forgotResetStatus) forgotResetStatus.textContent = "";
    const username = forgotUsernameInput ? forgotUsernameInput.value.trim() : "";
    const newPassword = forgotNewPwInput ? forgotNewPwInput.value : "";
    const hostPasscode = forgotPasscodeInput ? forgotPasscodeInput.value : "";
    if (!username || !newPassword) {
      if (forgotResetStatus) forgotResetStatus.textContent = "Enter username and new password.";
      return;
    }
    const res = await fetch("/auth/forgot-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, new_password: newPassword, host_passcode: hostPasscode }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (forgotResetStatus) forgotResetStatus.textContent = data.error || "Could not reset password.";
      return;
    }
    if (forgotResetStatus) forgotResetStatus.textContent = "Password updated! You can sign in now.";
    if (authUsernameInput) authUsernameInput.value = username;
    if (forgotNewPwInput) forgotNewPwInput.value = "";
  });
}

if (accountChangePwBtn && changePasswordModal) {
  accountChangePwBtn.addEventListener("click", () => {
    if (changePwStatus) changePwStatus.textContent = "";
    changePasswordModal.hidden = false;
    if (changeCurrentPwInput) changeCurrentPwInput.focus();
  });
}

if (changePwCancelBtn && changePasswordModal) {
  changePwCancelBtn.addEventListener("click", () => {
    changePasswordModal.hidden = true;
  });
}

if (changePwSubmitBtn) {
  changePwSubmitBtn.addEventListener("click", async () => {
    if (changePwStatus) changePwStatus.textContent = "";
    const currentPassword = changeCurrentPwInput ? changeCurrentPwInput.value : "";
    const newPassword = changeNewPwInput ? changeNewPwInput.value : "";
    const res = await fetch("/auth/change-password", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      if (changePwStatus) changePwStatus.textContent = data.error || "Could not update password.";
      return;
    }
    if (changeCurrentPwInput) changeCurrentPwInput.value = "";
    if (changeNewPwInput) changeNewPwInput.value = "";
    if (changePwStatus) changePwStatus.textContent = "Password updated!";
  });
}

if (authLoginSubmitBtn) {
  authLoginSubmitBtn.addEventListener("click", () => { void submitAccountLogin(); });
}

if (authPasswordInput) {
  authPasswordInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      void submitAccountLogin();
    }
  });
}

if (accountLogoutBtn) {
  accountLogoutBtn.addEventListener("click", async () => {
    try {
      await fetch("/auth/logout", { method: "POST" });
    } catch {}
    window.location.reload();
  });
}

if (createUserBtn) {
  createUserBtn.addEventListener("click", async () => {
    if (adminUsersStatus) adminUsersStatus.textContent = "";
    const username = newUserNameInput ? newUserNameInput.value.trim() : "";
    const password = newUserPassInput ? newUserPassInput.value : "";
    const role = newUserRoleSelect ? newUserRoleSelect.value : "member";
    if (!username || !password) {
      if (adminUsersStatus) adminUsersStatus.textContent = "Enter username and password.";
      return;
    }
    try {
      const res = await fetch("/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password, role }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (adminUsersStatus) adminUsersStatus.textContent = data.error || "Could not create user.";
        return;
      }
      if (newUserNameInput) newUserNameInput.value = "";
      if (newUserPassInput) newUserPassInput.value = "";
      if (adminUsersStatus) adminUsersStatus.textContent = `Created user ${data.user.username}.`;
      await refreshAdminUsers();
    } catch {
      if (adminUsersStatus) adminUsersStatus.textContent = "Network error.";
    }
  });
}

document.querySelectorAll(".password-toggle-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    const targetId = btn.getAttribute("data-target");
    const field = targetId ? document.getElementById(targetId) : null;
    if (!field) return;
    const reveal = field.type === "password";
    field.type = reveal ? "text" : "password";
    btn.textContent = reveal ? "🙈" : "👁";
    btn.setAttribute("aria-label", reveal ? "Hide password" : "Show password");
  });
});

const queueStatusPill = document.getElementById("queue-status-pill");

async function refreshQueueStatus() {
  if (!queueStatusPill) return;
  try {
    const res = await fetch("/queue/status");
    if (!res.ok) return;
    const st = await res.json();
    const active = st.active || 0;
    const waiting = st.waiting || 0;
    if (active > 0 || waiting > 0) {
      queueStatusPill.textContent = `⏳ AI Queue: ${active}/${st.max_concurrent} active · ${waiting} waiting`;
      queueStatusPill.hidden = false;
    } else {
      queueStatusPill.hidden = true;
    }
  } catch {}
}

void refreshAuthState();
void refreshQueueStatus();
setInterval(() => { void refreshQueueStatus(); }, 4000);

sendBtn.addEventListener("click", () => {
  if (isGenerating) {
    controller.abort();
    return;
  }
  sendMessage();
});

input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.shiftKey) return;

  if (e.key === "Enter") {
    e.preventDefault();
    if (!isGenerating) sendMessage();
  }
});
