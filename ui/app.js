const skillsState = setupChips({
  inputId: "skillsInput",
  addId: "skillsAdd",
  chipsId: "skillsChips",
  countId: "skillsCount",
  max: 10,
});

const rolesState = setupChips({
  inputId: "rolesInput",
  addId: "rolesAdd",
  chipsId: "rolesChips",
  countId: "rolesCount",
  max: 10,
});

const sheetUrlInput = document.getElementById("sheetUrl");
const credentialsFile = document.getElementById("credentialsFile");
const credentialsHint = document.getElementById("credentialsHint");
const credentialsBrowse = document.getElementById("credentialsBrowse");
const resumeFile = document.getElementById("resumeFile");
const resumeHint = document.getElementById("resumeHint");
const resumeBrowse = document.getElementById("resumeBrowse");
const saveButton = document.getElementById("saveConfig");
const dryRunButton = document.getElementById("runDry");
const runNowButton = document.getElementById("runNow");
const statusLabel = document.getElementById("status");
const outputBox = document.getElementById("output");

const fileState = {
  credentialsPath: "",
  resumePath: "",
};

credentialsFile.addEventListener("change", () => {
  const file = credentialsFile.files?.[0];
  fileState.credentialsPath = file?.path || "";
  credentialsHint.textContent = file ? file.name : "No file selected.";
});

resumeFile.addEventListener("change", () => {
  const file = resumeFile.files?.[0];
  fileState.resumePath = file?.path || "";
  resumeHint.textContent = file ? file.name : "No file selected.";
});

credentialsBrowse.addEventListener("click", async () => {
  if (!window.pywebview) {
    setStatus("Run ui_app.py to use file dialogs.");
    return;
  }
  const path = await window.pywebview.api.pick_credentials();
  if (path) {
    fileState.credentialsPath = path;
    credentialsHint.textContent = path;
  }
});

resumeBrowse.addEventListener("click", async () => {
  if (!window.pywebview) {
    setStatus("Run ui_app.py to use file dialogs.");
    return;
  }
  const path = await window.pywebview.api.pick_resume();
  if (path) {
    fileState.resumePath = path;
    resumeHint.textContent = path;
  }
});

saveButton.addEventListener("click", async () => {
  if (!window.pywebview) {
    setStatus("Run ui_app.py to save config.yaml.");
    return;
  }
  setStatus("Saving config...");
  const payload = {
    sheet_url: sheetUrlInput.value.trim(),
    credentials_path: fileState.credentialsPath,
    resume_path: fileState.resumePath,
    roles: rolesState.items,
    custom_keywords: skillsState.items,
  };
  const result = await window.pywebview.api.save_config(payload);
  setStatus(result?.message || "Saved.");
});

dryRunButton.addEventListener("click", async () => {
  if (!window.pywebview) {
    setStatus("Run ui_app.py to execute a dry-run.");
    return;
  }
  setStatus("Running dry-run...");
  outputBox.textContent = "";
  const payload = buildPayload();
  await window.pywebview.api.save_config(payload);
  const result = await window.pywebview.api.run_jobbot(true);
  if (result?.ok) {
    setStatus("Dry-run completed.");
  } else {
    setStatus("Dry-run failed. See output.");
  }
  outputBox.textContent = result?.output || "";
});

runNowButton.addEventListener("click", async () => {
  if (!window.pywebview) {
    setStatus("Run ui_app.py to execute a run.");
    return;
  }
  setStatus("Running job bot...");
  outputBox.textContent = "";
  const payload = buildPayload();
  await window.pywebview.api.save_config(payload);
  const result = await window.pywebview.api.run_jobbot(false);
  if (result?.ok) {
    setStatus("Run completed.");
  } else {
    setStatus("Run failed. See output.");
  }
  outputBox.textContent = result?.output || "";
});

function setStatus(text) {
  statusLabel.textContent = text;
}

function buildPayload() {
  return {
    sheet_url: sheetUrlInput.value.trim(),
    credentials_path: fileState.credentialsPath,
    resume_path: fileState.resumePath,
    roles: rolesState.items,
    custom_keywords: skillsState.items,
  };
}

function loadConfigValues(data) {
  if (!data) {
    return;
  }
  if (data.sheet_url) {
    sheetUrlInput.value = data.sheet_url;
  }
  if (data.credentials_path) {
    fileState.credentialsPath = data.credentials_path;
    credentialsHint.textContent = data.credentials_path;
  }
  if (data.resume_path) {
    fileState.resumePath = data.resume_path;
    resumeHint.textContent = data.resume_path;
  }
  if (Array.isArray(data.roles)) {
    rolesState.setItems(data.roles);
  }
  if (Array.isArray(data.custom_keywords)) {
    skillsState.setItems(data.custom_keywords);
  }
}

window.refreshFromConfig = loadConfigValues;

function tryLoadConfig() {
  if (!window.pywebview) {
    return;
  }
  window.pywebview.api.load_config().then(loadConfigValues);
}

if (window.pywebview) {
  tryLoadConfig();
} else {
  window.addEventListener("pywebviewready", tryLoadConfig);
}

function setupChips({ inputId, addId, chipsId, countId, max }) {
  const input = document.getElementById(inputId);
  const addButton = document.getElementById(addId);
  const chips = document.getElementById(chipsId);
  const count = document.getElementById(countId);
  const items = [];

  const updateCount = () => {
    count.textContent = `${items.length} / ${max}`;
  };

  const render = () => {
    chips.innerHTML = "";
    items.forEach((item) => {
      const chip = document.createElement("div");
      chip.className = "chip";
      chip.textContent = item;

      const button = document.createElement("button");
      button.type = "button";
      button.setAttribute("aria-label", `Remove ${item}`);
      button.textContent = "x";
      button.addEventListener("click", () => {
        const index = items.indexOf(item);
        if (index >= 0) {
          items.splice(index, 1);
          render();
          updateCount();
        }
      });

      chip.appendChild(button);
      chips.appendChild(chip);
    });
  };

  const addValue = (value) => {
    const trimmed = value.trim();
    if (!trimmed) {
      return;
    }
    if (items.length >= max) {
      return;
    }
    if (items.find((item) => item.toLowerCase() === trimmed.toLowerCase())) {
      return;
    }
    items.push(trimmed);
    render();
    updateCount();
  };

  const handleSubmit = () => {
    addValue(input.value);
    input.value = "";
  };

  input.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      handleSubmit();
    }
  });

  addButton.addEventListener("click", handleSubmit);

  updateCount();
  render();

  return {
    get items() {
      return [...items];
    },
    setItems(values) {
      items.length = 0;
      values.slice(0, max).forEach((value) => {
        addValue(value);
      });
    },
  };
}
