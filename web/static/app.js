const chatBox = document.getElementById("chat-box");
const input = document.getElementById("message-input");
const sendBtn = document.getElementById("send-btn");
const memoryToggle = document.getElementById("memory-toggle");
const memoryKey = "neuraxai.memory";

try {
  memoryToggle.checked = localStorage.getItem(memoryKey) !== "false";
} catch {
  // Keep the HTML default when storage is unavailable.
}

memoryToggle.addEventListener("change", () => {
  try {
    localStorage.setItem(memoryKey, String(memoryToggle.checked));
  } catch {
    // The checkbox still controls requests on this page.
  }
});

/* ---------- Global state ---------- */
let controller = null;
let isGenerating = false;
let shouldAutoScroll = true;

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

  if (cls === "ai") {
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
  controller = myController;
  isGenerating = true;
  setButtonState("stop");

  try {
    const response = await fetch("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message: msg,
        memory: memoryToggle.checked
      }),
      signal: myController.signal
    });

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
      if (done) {
        const trailingText = decoder.decode();
        if (trailingText) {
          fullText += trailingText;
          renderReply(aiDiv, fullText);
          scrollBottom();
        }
        break;
      }

      fullText += decoder.decode(value, { stream: true });
      renderReply(aiDiv, fullText);
      scrollBottom();
    }
  } catch (err) {
    if (err.name === "AbortError") {
      const note = document.createElement("div");
      note.className = "stopped-note";
      note.textContent = "Generation stopped";
      aiDiv.append(note);
      scrollBottom();
    } else {
      aiDiv.classList.add("error");
      aiDiv.textContent = "Could not complete the chat request. Try again.";
    }
  } finally {
    if (controller === myController) {
      controller = null;
      isGenerating = false;
      setButtonState("send");
    }
  }
}

/* ---------- Events ---------- */
setButtonState("send");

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
