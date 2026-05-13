const state = {
  audioUrl: "",
  taskTimers: new Map(),
};

const themeToggle = document.getElementById("themeToggle");
const themeLabel = document.getElementById("themeLabel");
const renameForm = document.getElementById("renameForm");
const renameMode = document.getElementById("renameMode");
const renameResult = document.getElementById("renameResult");
const audioLookupForm = document.getElementById("audioLookupForm");
const audioPanel = document.getElementById("audioPanel");
const playlistForm = document.getElementById("playlistForm");
const playlistTask = document.getElementById("playlistTask");

function initTheme() {
  const saved = localStorage.getItem("magical-theme") || "dark";
  document.body.dataset.theme = saved;
  themeLabel.textContent = saved === "dark" ? "Dark mode" : "Light mode";
}

function toggleTheme() {
  const next = document.body.dataset.theme === "dark" ? "light" : "dark";
  document.body.dataset.theme = next;
  localStorage.setItem("magical-theme", next);
  themeLabel.textContent = next === "dark" ? "Dark mode" : "Light mode";
}

function showToast(message, tone = "default") {
  const toast = document.createElement("div");
  toast.className = "toast";
  toast.dataset.tone = tone;
  toast.textContent = message;
  document.body.appendChild(toast);
  requestAnimationFrame(() => toast.classList.add("show"));
  window.setTimeout(() => {
    toast.classList.remove("show");
    window.setTimeout(() => toast.remove(), 220);
  }, 2600);
}

async function apiPost(url, payload) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.error || "Something went wrong.");
  }
  return data;
}

function updateRenameFields() {
  const mode = renameMode.value;
  document.querySelectorAll(".conditional").forEach((element) => {
    const visible = element.dataset.mode === mode;
    element.style.display = visible ? "flex" : "none";
    element.querySelectorAll("input").forEach((input) => {
      input.required = visible;
      if (!visible) {
        input.value = "";
      }
    });
  });
}

function renderRenameResult(result) {
  if (!result.files || result.files.length === 0) {
    renameResult.innerHTML = `<p class="result-placeholder">No files were found in that folder.</p>`;
    return;
  }

  const items = result.files
    .map(
      (file) => `
        <li class="rename-item">
          <strong>${escapeHtml(file.from)}</strong>
          <span>${escapeHtml(file.to)}</span>
        </li>
      `
    )
    .join("");

  renameResult.innerHTML = `
    <div class="status-badge" data-status="completed">${result.renamed_count} files updated</div>
    <ul class="rename-list">${items}</ul>
  `;
}

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderTask(container, task) {
  const logs = task.logs.length
    ? task.logs
        .slice(-40)
        .map((line) => `<p class="log-line">${escapeHtml(line)}</p>`)
        .join("")
    : `<p class="result-placeholder">Waiting for updates...</p>`;

  const title = task.status === "failed" && task.error ? `${task.title}: ${task.error}` : task.title;

  container.innerHTML = `
    <div class="status-badge" data-status="${task.status}">${escapeHtml(title)} - ${escapeHtml(task.status)}</div>
    <div class="log-list">${logs}</div>
  `;
}

async function pollTask(taskId, container) {
  async function tick() {
    try {
      const response = await fetch(`/api/tasks/${taskId}`);
      const task = await response.json();
      if (!response.ok) {
        throw new Error(task.error || "Task lookup failed.");
      }

      renderTask(container, task);

      if (task.status === "completed") {
        showToast(`${task.title} completed.`);
        clearInterval(state.taskTimers.get(taskId));
        state.taskTimers.delete(taskId);
      }

      if (task.status === "failed") {
        showToast(`${task.title} failed.`, "error");
        clearInterval(state.taskTimers.get(taskId));
        state.taskTimers.delete(taskId);
      }
    } catch (error) {
      clearInterval(state.taskTimers.get(taskId));
      state.taskTimers.delete(taskId);
      container.innerHTML = `<p class="result-placeholder">${escapeHtml(error.message)}</p>`;
    }
  }

  await tick();
  const timer = setInterval(tick, 1400);
  state.taskTimers.set(taskId, timer);
}

function renderAudioLookup(data) {
  if (!data.languages || data.languages.length === 0) {
    audioPanel.innerHTML = `<p class="result-placeholder">No language tracks were found for that video.</p>`;
    return;
  }

  const template = document.getElementById("audioDownloadTemplate");
  const fragment = template.content.cloneNode(true);
  fragment.getElementById("audioTitle").textContent = data.title;

  const form = fragment.getElementById("audioDownloadForm");
  const hiddenInput = fragment.getElementById("audioFormatId");
  const picker = fragment.getElementById("audioLanguagePicker");
  const trigger = fragment.getElementById("audioLanguageTrigger");
  const value = fragment.getElementById("audioLanguageValue");
  const menu = fragment.getElementById("audioLanguageMenu");
  const customFolderField = fragment.getElementById("audioCustomFolderField");
  const taskCard = fragment.getElementById("audioTask");

  function setSelected(language) {
    hiddenInput.value = language.format_id;
    value.textContent = `${language.name} (${language.code}) - ${language.abr} kbps`;
    menu.querySelectorAll(".custom-select__option").forEach((option) => {
      option.classList.toggle("is-selected", option.dataset.formatId === language.format_id);
    });
  }

  function closeMenu() {
    picker.classList.remove("open");
    trigger.setAttribute("aria-expanded", "false");
  }

  data.languages.forEach((language, index) => {
    const option = document.createElement("button");
    option.type = "button";
    option.className = "custom-select__option";
    option.dataset.formatId = language.format_id;
    option.setAttribute("role", "option");
    option.innerHTML = `
      <strong>${escapeHtml(language.name)} (${escapeHtml(language.code)})</strong>
      <span>${escapeHtml(String(language.abr))} kbps</span>
    `;
    option.addEventListener("click", () => {
      setSelected(language);
      closeMenu();
    });
    menu.appendChild(option);

    if (index === 0) {
      setSelected(language);
    }
  });

  trigger.addEventListener("click", () => {
    const shouldOpen = !picker.classList.contains("open");
    picker.classList.toggle("open", shouldOpen);
    trigger.setAttribute("aria-expanded", shouldOpen ? "true" : "false");
  });

  form.querySelectorAll('input[name="save_mode"]').forEach((radio) => {
    radio.addEventListener("change", () => {
      const showCustom = form.querySelector('input[name="save_mode"]:checked').value === "custom";
      customFolderField.style.display = showCustom ? "flex" : "none";
      const customInput = customFolderField.querySelector('input[name="custom_save_folder"]');
      customInput.required = showCustom;
    });
  });

  document.addEventListener("click", (event) => {
    if (!picker.contains(event.target)) {
      closeMenu();
    }
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    button.disabled = true;
    button.textContent = "Starting...";

    try {
      const formData = new FormData(form);
      const saveMode = formData.get("save_mode");
      const payload = {
        url: state.audioUrl,
        format_id: formData.get("format_id"),
        save_folder: saveMode === "custom" ? formData.get("custom_save_folder") : "completed",
      };
      const result = await apiPost("/api/audio/download", payload);
      taskCard.innerHTML = `<p class="result-placeholder">Connecting to download task...</p>`;
      await pollTask(result.task_id, taskCard);
    } catch (error) {
      taskCard.innerHTML = `<p class="result-placeholder">${escapeHtml(error.message)}</p>`;
      showToast(error.message, "error");
    } finally {
      button.disabled = false;
      button.textContent = "Download Selected Audio";
    }
  });

  audioPanel.innerHTML = "";
  audioPanel.appendChild(fragment);
}

if (renameForm) {
  renameForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = renameForm.querySelector("button");
    button.disabled = true;
    button.textContent = "Renaming...";

    try {
      const payload = Object.fromEntries(new FormData(renameForm).entries());
      const result = await apiPost("/api/rename", payload);
      renderRenameResult(result);
      showToast("Rename operation completed.");
    } catch (error) {
      renameResult.innerHTML = `<p class="result-placeholder">${escapeHtml(error.message)}</p>`;
      showToast(error.message, "error");
    } finally {
      button.disabled = false;
      button.textContent = "Run Rename";
    }
  });
}

if (audioLookupForm) {
  audioLookupForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = audioLookupForm.querySelector("button");
    button.disabled = true;
    button.textContent = "Checking...";

    try {
      const url = new FormData(audioLookupForm).get("url");
      state.audioUrl = url;
      const data = await apiPost("/api/audio/languages", { url });
      renderAudioLookup(data);
      showToast("Languages loaded.");
    } catch (error) {
      audioPanel.innerHTML = `<p class="result-placeholder">${escapeHtml(error.message)}</p>`;
      showToast(error.message, "error");
    } finally {
      button.disabled = false;
      button.textContent = "Find Languages";
    }
  });
}

if (playlistForm) {
  playlistForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = playlistForm.querySelector("button");
    button.disabled = true;
    button.textContent = "Starting...";

    try {
      const payload = Object.fromEntries(new FormData(playlistForm).entries());
      const result = await apiPost("/api/playlist/download", payload);
      playlistTask.innerHTML = `<p class="result-placeholder">Connecting to download task...</p>`;
      await pollTask(result.task_id, playlistTask);
    } catch (error) {
      playlistTask.innerHTML = `<p class="result-placeholder">${escapeHtml(error.message)}</p>`;
      showToast(error.message, "error");
    } finally {
      button.disabled = false;
      button.textContent = "Start Download";
    }
  });
}

if (themeToggle) {
  themeToggle.addEventListener("click", toggleTheme);
}

if (renameMode) {
  renameMode.addEventListener("change", updateRenameFields);
}

initTheme();
if (renameMode) {
  updateRenameFields();
}
