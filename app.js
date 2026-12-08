const fileInput = document.getElementById("file");
const drop = document.getElementById("drop");
const dropText = document.getElementById("drop-text");
const runBtn = document.getElementById("run");
const errorEl = document.getElementById("error");
const resultEl = document.getElementById("result");
const bodyEl = document.getElementById("body");
const summaryEl = document.getElementById("summary");

const GROUP_CLASS = { "Must-fix": "must", "Should-fix": "should", "Optional": "opt", "Question": "q", "None": "none" };
let file = null;

function setFile(f) {
  file = f;
  dropText.textContent = f ? f.name : "Drop a file here or click to browse";
  runBtn.disabled = !f;
}

fileInput.addEventListener("change", () => setFile(fileInput.files[0] || null));
["dragover", "dragenter"].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.add("over"); }));
["dragleave", "drop"].forEach(e => drop.addEventListener(e, ev => { ev.preventDefault(); drop.classList.remove("over"); }));
drop.addEventListener("drop", ev => { if (ev.dataTransfer.files[0]) setFile(ev.dataTransfer.files[0]); });

function el(tag, text, cls) {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
}

function traceRow(r) {
  const tr = el("tr", undefined, "trace");
  tr.hidden = true;
  const td = el("td"); td.colSpan = 3;
  const t = el("table", undefined, "trace-table");
  const head = el("tr");
  ["Word", "Symbol", "Tone state", "Priority state"].forEach(h => head.appendChild(el("th", h)));
  t.appendChild(head);
  r.trace.forEach(s => {
    const row = el("tr");
    [s.word, s.symbol, s.tone_state, s.priority_state].forEach(v => row.appendChild(el("td", v)));
    t.appendChild(row);
  });
  td.appendChild(t); tr.appendChild(td);
  return tr;
}

function render(data) {
  bodyEl.replaceChildren();
  let current = null;
  data.rows.forEach(r => {
    if (r.priority !== current) {
      current = r.priority;
      const count = data.rows.filter(x => x.priority === current).length;
      const g = el("tr", undefined, "group " + GROUP_CLASS[current]);
      const td = el("td", `${current} (${count})`); td.colSpan = 3;
      g.appendChild(td); bodyEl.appendChild(g);
    }
    const tr = el("tr", undefined, "row");
    tr.appendChild(el("td", r.section));
    tr.appendChild(el("td", r.comment));
    tr.appendChild(el("td", r.tone, "tone " + r.tone));
    const tt = traceRow(r);
    tr.addEventListener("click", () => { tt.hidden = !tt.hidden; });
    bodyEl.append(tr, tt);
  });
  summaryEl.textContent = `${data.rows.length} comments, sorted by priority.`;
  resultEl.hidden = false;
}

runBtn.addEventListener("click", async () => {
  errorEl.hidden = true; resultEl.hidden = true;
  runBtn.disabled = true; runBtn.textContent = "Screening...";
  const fd = new FormData(); fd.append("file", file);
  try {
    const res = await fetch("/api/screen", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || "Request failed.");
    render(data);
  } catch (e) {
    errorEl.textContent = e.message; errorEl.hidden = false;
  } finally {
    runBtn.disabled = false; runBtn.textContent = "Screen comments";
  }
});
