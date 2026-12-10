(() => {
  "use strict";

  const ALLOWED_EXTENSIONS = [".docx", ".xlsx", ".xlsm"];
  const MAX_FILE_BYTES = 4 * 1024 * 1024;
  const PRIORITY_ORDER = ["Must-fix", "Should-fix", "Optional", "Question", "None"];
  const PRIORITY_CLASS = {
    "Must-fix": "priority-must",
    "Should-fix": "priority-should",
    "Optional": "priority-optional",
    "Question": "priority-question",
    "None": "priority-none",
  };
  const VALID_PAGES = ["analyzer", "checklist", "how-it-works"];

  const state = {
    currentPage: "analyzer",
    selectedFile: null,
    results: null,
    completedIds: new Set(),
    expandedTraceIds: new Set(),
    isLoading: false,
  };

  // Navigation elements
  const navTabs = Array.from(document.querySelectorAll(".nav-tab[data-page]"));
  const brandLink = document.querySelector(".brand[data-nav]");
  const navChecklistBadge = document.getElementById("nav-checklist-badge");
  const pageViews = {
    analyzer: document.getElementById("page-analyzer"),
    checklist: document.getElementById("page-checklist"),
    "how-it-works": document.getElementById("page-how-it-works"),
  };

  // Analyzer elements
  const dropZone = document.getElementById("drop-zone");
  const fileInput = document.getElementById("file-input");
  const browseBtn = document.getElementById("browse-btn");
  const selectedFileBar = document.getElementById("selected-file-bar");
  const selectedFilename = document.getElementById("selected-filename");
  const selectedFilesize = document.getElementById("selected-filesize");
  const removeFileBtn = document.getElementById("remove-file-btn");
  const errorBanner = document.getElementById("error-banner");
  const screenBtn = document.getElementById("screen-btn");
  const screenSpinner = document.getElementById("screen-spinner");
  const screenBtnLabel = document.getElementById("screen-btn-label");
  const resultsSection = document.getElementById("results-section");
  const resultsSummary = document.getElementById("results-summary");
  const resultsSortNote = document.getElementById("results-sort-note");
  const resultsEmpty = document.getElementById("results-empty");
  const resultsCards = document.getElementById("results-cards");
  const openChecklistBtn = document.getElementById("open-checklist-btn");

  // Checklist elements
  const checklistEmpty = document.getElementById("checklist-empty");
  const checklistContent = document.getElementById("checklist-content");
  const goToAnalyzerBtn = document.getElementById("go-to-analyzer-btn");
  const progressCounts = document.getElementById("progress-counts");
  const progressPercentage = document.getElementById("progress-percentage");
  const progressBarRole = document.getElementById("progress-bar-role");
  const progressFill = document.getElementById("progress-fill");
  const checklistGroups = document.getElementById("checklist-groups");

  function createEl(tag, options = {}) {
    const node = document.createElement(tag);
    if (options.className) node.className = options.className;
    if (options.text !== undefined) node.textContent = options.text;
    if (options.attrs) {
      Object.entries(options.attrs).forEach(([k, v]) => node.setAttribute(k, v));
    }
    return node;
  }

  function formatBytes(bytes) {
    if (!Number.isFinite(bytes) || bytes < 0) return "";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  }

  function getFileExtension(filename) {
    const idx = filename.lastIndexOf(".");
    return idx >= 0 ? filename.slice(idx).toLowerCase() : "";
  }

  function showError(message) {
    errorBanner.textContent = message;
    errorBanner.hidden = false;
  }

  function clearError() {
    errorBanner.textContent = "";
    errorBanner.hidden = true;
  }

  function updateScreenButtonState() {
    screenBtn.disabled = state.isLoading || !state.selectedFile;
    screenSpinner.hidden = !state.isLoading;
    screenBtnLabel.textContent = state.isLoading ? "Screening..." : "Screen Comments";
  }

  function setSelectedFile(file) {
    clearError();

    if (!file) {
      state.selectedFile = null;
      fileInput.value = "";
      selectedFileBar.hidden = true;
      selectedFilename.textContent = "";
      selectedFilesize.textContent = "";
      updateScreenButtonState();
      return;
    }

    const ext = getFileExtension(file.name);
    if (!ALLOWED_EXTENSIONS.includes(ext)) {
      state.selectedFile = null;
      fileInput.value = "";
      selectedFileBar.hidden = true;
      showError("Unsupported file type. Please upload a DOCX, XLSX, or XLSM file.");
      updateScreenButtonState();
      return;
    }

    if (file.size === 0) {
      state.selectedFile = null;
      fileInput.value = "";
      selectedFileBar.hidden = true;
      showError("The selected file is empty. Please choose a valid document.");
      updateScreenButtonState();
      return;
    }

    if (file.size > MAX_FILE_BYTES) {
      state.selectedFile = null;
      fileInput.value = "";
      selectedFileBar.hidden = true;
      showError("The selected file exceeds the 4 MB limit.");
      updateScreenButtonState();
      return;
    }

    state.selectedFile = file;
    selectedFilename.textContent = file.name;
    selectedFilesize.textContent = formatBytes(file.size);
    selectedFileBar.hidden = false;
    updateScreenButtonState();
  }

  function navigateTo(page, updateHash = true) {
    const target = VALID_PAGES.includes(page) ? page : "analyzer";
    state.currentPage = target;

    Object.entries(pageViews).forEach(([key, section]) => {
      section.hidden = key !== target;
    });

    navTabs.forEach((tab) => {
      const isCurrent = tab.dataset.page === target;
      tab.classList.toggle("is-active", isCurrent);
      if (isCurrent) {
        tab.setAttribute("aria-current", "page");
      } else {
        tab.removeAttribute("aria-current");
      }
    });

    if (updateHash && window.location.hash !== `#${target}`) {
      history.replaceState(null, "", `#${target}`);
    }

    if (target === "how-it-works") {
      loadMachineReport();
    }
  }

  function buildTraceTable(trace) {
    if (!Array.isArray(trace) || trace.length === 0) {
      return createEl("p", {
        className: "trace-empty-note",
        text: "No recognized word tokens in this comment.",
      });
    }

    const wrap = createEl("div", { className: "trace-table-wrap" });
    const table = createEl("table", { className: "trace-table" });

    const thead = createEl("thead");
    const headRow = createEl("tr");
    ["Word", "Symbol", "Tone State", "Priority State", "Product State"].forEach((heading) => {
      headRow.appendChild(createEl("th", { text: heading }));
    });
    thead.appendChild(headRow);
    table.appendChild(thead);

    const tbody = createEl("tbody");
    trace.forEach((entry) => {
      const tr = createEl("tr");
      tr.appendChild(createEl("td", { text: entry.word }));

      const symbolTd = createEl("td");
      symbolTd.appendChild(createEl("span", { className: "symbol-pill", text: entry.symbol }));
      tr.appendChild(symbolTd);

      tr.appendChild(createEl("td", { text: entry.tone_state }));
      tr.appendChild(createEl("td", { text: entry.priority_state }));
      tr.appendChild(createEl("td", { text: entry.product_state }));
      tbody.appendChild(tr);
    });

    table.appendChild(tbody);
    wrap.appendChild(table);
    return wrap;
  }

  function renderAnalyzerResults() {
    resultsCards.replaceChildren();

    if (!state.results) {
      resultsSection.hidden = true;
      return;
    }

    const rows = Array.isArray(state.results.rows) ? state.results.rows : [];
    const total = rows.length;

    resultsSection.hidden = false;
    resultsSummary.textContent = `${total} ${total === 1 ? "comment" : "comments"} screened.`;
    resultsSortNote.textContent =
      "Results are sorted by priority: Must-fix, Should-fix, Optional, Question, and None.";

    if (total === 0) {
      resultsEmpty.hidden = false;
      return;
    }

    resultsEmpty.hidden = true;

    rows.forEach((row, index) => {
      const priorityCls = PRIORITY_CLASS[row.priority] || "priority-none";
      const card = createEl("article", { className: "comment-card" });

      const top = createEl("div", { className: "comment-card-top" });

      const metaLeft = createEl("div", { className: "comment-meta-left" });
      metaLeft.appendChild(createEl("span", { className: "comment-number", text: `#${index + 1}` }));
      metaLeft.appendChild(
        createEl("span", {
          className: "section-label",
          text: row.section ? row.section : "Unspecified section",
        })
      );

      const badges = createEl("div", { className: "badges-row" });
      badges.appendChild(
        createEl("span", {
          className: `tone-badge tone-${row.tone}`,
          text: `Tone: ${row.tone}`,
        })
      );
      badges.appendChild(
        createEl("span", {
          className: `priority-badge ${priorityCls}`,
          text: row.priority,
        })
      );

      top.append(metaLeft, badges);
      card.appendChild(top);

      card.appendChild(createEl("p", { className: "comment-body", text: row.comment }));

      const footer = createEl("div", { className: "comment-card-footer" });
      const isExpanded = state.expandedTraceIds.has(index);
      const toggleBtn = createEl("button", {
        className: "trace-toggle-btn",
        text: isExpanded ? "Hide State Trace" : "View State Trace",
        attrs: {
          type: "button",
          "aria-expanded": String(isExpanded),
        },
      });

      const tracePanel = createEl("div", { className: "trace-panel" });
      tracePanel.hidden = !isExpanded;
      tracePanel.appendChild(buildTraceTable(row.trace));

      toggleBtn.addEventListener("click", () => {
        const nextExpanded = tracePanel.hidden;
        tracePanel.hidden = !nextExpanded;
        toggleBtn.setAttribute("aria-expanded", String(nextExpanded));
        toggleBtn.textContent = nextExpanded ? "Hide State Trace" : "View State Trace";
        if (nextExpanded) {
          state.expandedTraceIds.add(index);
        } else {
          state.expandedTraceIds.delete(index);
        }
      });

      footer.appendChild(toggleBtn);
      card.append(footer, tracePanel);
      resultsCards.appendChild(card);
    });
  }

  function updateChecklistProgress() {
    const rows = state.results && Array.isArray(state.results.rows) ? state.results.rows : [];
    const total = rows.length;
    const completed = state.completedIds.size;
    const pct = total === 0 ? 0 : Math.round((completed / total) * 100);

    progressCounts.textContent = `${completed} of ${total} ${total === 1 ? "comment" : "comments"} completed`;
    progressPercentage.textContent = `${pct}%`;
    progressFill.style.width = `${pct}%`;
    progressBarRole.setAttribute("aria-valuenow", String(pct));

    if (total > 0) {
      navChecklistBadge.textContent = `${completed}/${total}`;
      navChecklistBadge.hidden = false;
    } else {
      navChecklistBadge.hidden = true;
    }
  }

  function renderChecklist() {
    checklistGroups.replaceChildren();

    const rows = state.results && Array.isArray(state.results.rows) ? state.results.rows : [];
    if (rows.length === 0) {
      checklistEmpty.hidden = false;
      checklistContent.hidden = true;
      updateChecklistProgress();
      return;
    }

    checklistEmpty.hidden = true;
    checklistContent.hidden = false;
    updateChecklistProgress();

    const order =
      Array.isArray(state.results.order) && state.results.order.length > 0
        ? state.results.order
        : PRIORITY_ORDER;

    order.forEach((priorityName) => {
      const grouped = rows
        .map((row, index) => ({ row, index }))
        .filter((item) => item.row.priority === priorityName);

      const priorityCls = PRIORITY_CLASS[priorityName] || "priority-none";
      const groupCard = createEl("section", { className: "card checklist-group" });

      const header = createEl("div", { className: "checklist-group-header" });
      const titleWrap = createEl("div", { className: "checklist-group-title-wrap" });
      titleWrap.appendChild(
        createEl("span", {
          className: `priority-badge ${priorityCls}`,
          text: priorityName,
        })
      );
      titleWrap.appendChild(
        createEl("h2", {
          className: "checklist-group-title",
          text: `${priorityName} Comments`,
        })
      );

      header.appendChild(titleWrap);
      header.appendChild(
        createEl("span", {
          className: "group-count-pill",
          text: `${grouped.length} ${grouped.length === 1 ? "comment" : "comments"}`,
        })
      );
      groupCard.appendChild(header);

      if (grouped.length === 0) {
        groupCard.appendChild(
          createEl("p", {
            className: "checklist-group-empty",
            text: "No comments assigned to this priority.",
          })
        );
        checklistGroups.appendChild(groupCard);
        return;
      }

      const list = createEl("ul", { className: "checklist-items" });

      grouped.forEach(({ row, index }) => {
        const isChecked = state.completedIds.has(index);
        const li = createEl("li", {
          className: `checklist-item${isChecked ? " is-completed" : ""}`,
        });

        const label = createEl("label", { className: "checklist-label" });
        const checkbox = createEl("input", {
          className: "checklist-checkbox",
          attrs: { type: "checkbox" },
        });
        checkbox.checked = isChecked;

        checkbox.addEventListener("change", () => {
          if (checkbox.checked) {
            state.completedIds.add(index);
          } else {
            state.completedIds.delete(index);
          }
          li.classList.toggle("is-completed", checkbox.checked);
          updateChecklistProgress();
        });

        const itemBody = createEl("div", { className: "checklist-item-body" });
        const meta = createEl("div", { className: "checklist-item-meta" });
        meta.appendChild(
          createEl("span", {
            className: "checklist-section-tag",
            text: row.section ? row.section : "Unspecified section",
          })
        );
        meta.appendChild(
          createEl("span", {
            className: `tone-badge tone-${row.tone}`,
            text: row.tone,
          })
        );

        const commentText = createEl("p", {
          className: "checklist-comment-text",
          text: row.comment,
        });

        itemBody.append(meta, commentText);
        label.append(checkbox, itemBody);
        li.appendChild(label);
        list.appendChild(li);
      });

      groupCard.appendChild(list);
      checklistGroups.appendChild(groupCard);
    });
  }

  const machineReportBody = document.getElementById("machine-report-body");
  let machineReportLoaded = false;

  function renderMachineReport(report) {
    machineReportBody.replaceChildren();

    const wrap = createEl("div", { className: "legend-table-wrap" });
    const table = createEl("table", { className: "legend-table" });
    const headRow = createEl("tr");
    ["Machine", "States", "Reachable", "After minimization", "Same outputs as original"].forEach((h) =>
      headRow.appendChild(createEl("th", { text: h }))
    );
    table.appendChild(createEl("thead")).appendChild(headRow);

    const tbody = createEl("tbody");
    [["Tone machine", report.tone], ["Priority machine", report.priority], ["Product machine", report.product]].forEach(
      ([label, m]) => {
        const tr = createEl("tr");
        [label, m.states, m.reachable, m.minimal_states, m.equivalent ? "Yes" : "No"].forEach((v) =>
          tr.appendChild(createEl("td", { text: String(v) }))
        );
        tbody.appendChild(tr);
      }
    );
    table.appendChild(tbody);
    wrap.appendChild(table);
    machineReportBody.appendChild(wrap);

    const notes = createEl("ul", { className: "step-bullets" });
    [["Tone machine", report.tone], ["Priority machine", report.priority]].forEach(([label, m]) => {
      if (m.merged.length === 0) {
        notes.appendChild(createEl("li", { text: `${label}: already minimal, so no states can be merged.` }));
      } else {
        m.merged.forEach((group) =>
          notes.appendChild(
            createEl("li", { text: `${label}: ${group.join(" and ")} are equivalent and merge into one state.` })
          )
        );
      }
    });
    const p = report.product;
    notes.appendChild(
      createEl("li", {
        text: `Product machine: ${p.reachable} of ${p.possible_pairs} possible state pairs are reachable. ` +
          `It gave the same tone and priority as the two machines run side by side on all ` +
          `${p.tested_strings.toLocaleString()} input strings of up to ${p.max_length} symbols ` +
          `(${p.mismatches} mismatches).`,
      })
    );
    machineReportBody.appendChild(notes);

    const pairs = [...report.tone.distinguishing, ...report.priority.distinguishing];
    if (pairs.length > 0) {
      const details = createEl("details", { className: "report-details" });
      details.appendChild(createEl("summary", { text: "Why some states with the same output are kept separate" }));
      const list = createEl("ul", { className: "step-bullets" });
      pairs.forEach((d) =>
        list.appendChild(
          createEl("li", {
            text: `${d.a} and ${d.b} both output ${d.output}, but after reading ${d.witness.join(", ")} ` +
              `they output ${d.a_after} and ${d.b_after}.`,
          })
        )
      );
      details.appendChild(list);
      machineReportBody.appendChild(details);
    }
  }

  async function loadMachineReport() {
    if (machineReportLoaded) return;
    try {
      const response = await fetch("/api/automata");
      if (!response.ok) throw new Error(`Server responded with ${response.status}.`);
      renderMachineReport(await response.json());
      machineReportLoaded = true;
    } catch (err) {
      machineReportBody.replaceChildren(
        createEl("p", { className: "trace-empty-note", text: "Could not load the verification results." })
      );
    }
  }

  async function screenSelectedFile() {
    if (state.isLoading) return;
    if (!state.selectedFile) {
      showError("Please choose a DOCX, XLSX, or XLSM document first.");
      return;
    }

    clearError();
    state.isLoading = true;
    updateScreenButtonState();

    const formData = new FormData();
    formData.append("file", state.selectedFile);

    try {
      const response = await fetch("/api/screen", {
        method: "POST",
        body: formData,
      });

      const contentType = response.headers.get("content-type") || "";
      let data = null;
      if (contentType.includes("application/json")) {
        data = await response.json();
      } else if (response.status === 413) {
        throw new Error("The uploaded file exceeds the 4 MB limit.");
      } else {
        throw new Error(`Unexpected server response (${response.status}).`);
      }

      if (!response.ok) {
        throw new Error((data && data.error) || "Could not screen the uploaded document.");
      }

      state.results = data;
      state.completedIds.clear();
      state.expandedTraceIds.clear();

      renderAnalyzerResults();
      renderChecklist();
    } catch (err) {
      if (err instanceof TypeError) {
        showError("Could not reach the server. If your file is close to or over 4 MB, try a smaller file.");
      } else {
        showError(err && err.message ? err.message : "An error occurred while screening the document.");
      }
    } finally {
      state.isLoading = false;
      updateScreenButtonState();
    }
  }

  // Event listeners: Navigation
  navTabs.forEach((tab) => {
    tab.addEventListener("click", () => navigateTo(tab.dataset.page));
  });

  if (brandLink) {
    brandLink.addEventListener("click", (ev) => {
      ev.preventDefault();
      navigateTo("analyzer");
    });
  }

  openChecklistBtn.addEventListener("click", () => navigateTo("checklist"));
  goToAnalyzerBtn.addEventListener("click", () => navigateTo("analyzer"));

  window.addEventListener("hashchange", () => {
    const hashPage = window.location.hash.replace("#", "");
    if (VALID_PAGES.includes(hashPage)) {
      navigateTo(hashPage, false);
    }
  });

  // Event listeners: File selection and drag-and-drop
  browseBtn.addEventListener("click", (ev) => {
    ev.stopPropagation();
    fileInput.click();
  });

  dropZone.addEventListener("click", () => {
    fileInput.click();
  });

  dropZone.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter" || ev.key === " ") {
      ev.preventDefault();
      fileInput.click();
    }
  });

  fileInput.addEventListener("change", () => {
    setSelectedFile(fileInput.files[0] || null);
  });

  ["dragenter", "dragover"].forEach((evtName) => {
    dropZone.addEventListener(evtName, (ev) => {
      ev.preventDefault();
      dropZone.classList.add("is-dragover");
    });
  });

  ["dragleave", "drop"].forEach((evtName) => {
    dropZone.addEventListener(evtName, (ev) => {
      ev.preventDefault();
      dropZone.classList.remove("is-dragover");
    });
  });

  dropZone.addEventListener("drop", (ev) => {
    const dropped = ev.dataTransfer && ev.dataTransfer.files ? ev.dataTransfer.files[0] : null;
    if (dropped) {
      setSelectedFile(dropped);
    }
  });

  removeFileBtn.addEventListener("click", () => {
    setSelectedFile(null);
  });

  screenBtn.addEventListener("click", screenSelectedFile);

  // Initial render
  const initialHash = window.location.hash.replace("#", "");
  navigateTo(VALID_PAGES.includes(initialHash) ? initialHash : "analyzer", false);
  updateScreenButtonState();
  renderChecklist();
})();