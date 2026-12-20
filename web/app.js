"use strict";

const el = id => document.getElementById(id);
const input = el("text");
const method = el("route");
let sequence = 0;

function node(tag, text, name = "") {
  const result = document.createElement(tag);
  result.textContent = text;
  result.className = name;
  return result;
}

async function post(path, data) {
  const response = await fetch("/v1/" + path, {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(data)
  });
  if (!response.ok) {
    const error = new Error("Request failed");
    error.status = response.status;
    throw error;
  }
  return response.json();
}

function locationText(row) {
  return row.physical_page != null ? "Page " + row.physical_page : "Line " + row.line;
}

function clearCitation(message) {
  el("verified").textContent = "";
  el("detail").replaceChildren(node("p", message, "empty"));
}

function showCitation(row) {
  const fields = node("dl", "");
  const data = [
    ["Source file", row.file],
    ["Physical page", row.physical_page ?? "Not paginated"],
    ["Printed label", row.printed_label ?? "Not recorded"],
    ["Line", row.line],
    ["Character span", row.start + "–" + row.end + " (end excluded)"]
  ];
  for (const [key, value] of data) fields.append(node("dt", key), node("dd", value));
  const ids = node("details", "");
  ids.append(node("summary", "Evidence and revision IDs"));
  for (const id of [row.evidence_id, row.revision_id]) ids.append(node("code", id));
  el("detail").replaceChildren(node("blockquote", row.quote), fields, ids);
  el("verified").textContent = "✓ Verified";
}

async function inspect(result, row, button, moveFocus) {
  const request = ++sequence;
  for (const b of el("results").children) b.setAttribute("aria-pressed", b === button);
  clearCitation("Checking source…");
  if (moveFocus && matchMedia("(max-width: 740px)").matches) el("citation").focus();
  try {
    const checked = await post("evidence", {
      scope: result.scope, release: result.release, generation: result.generation,
      evidence_id: row.evidence_id
    });
    if (sequence !== request) return;
    for (const field of ["evidence_id", "revision_id", "scope", "release", "source", "quote",
                         "physical_page", "printed_label", "line", "start", "end"]) {
      if (checked[field] !== row[field]) throw new Error("Citation changed");
    }
    showCitation(checked);
  } catch (error) {
    if (sequence !== request) return;
    clearCitation(error.status === 503
      ? "Verification failed. Check the local service logs."
      : "Citation unavailable. Search again to refresh the edition.");
  }
}

async function search() {
  const request = ++sequence;
  el("results").replaceChildren();
  el("count").textContent = "Searching…";
  clearCitation("Select a passage to check its source.");
  const route = method.value;
  try {
    const result = await post("search", {text: input.value.trim(), route});
    if (sequence !== request) return;
    const rows = result.evidence;
    if (!rows.length) {
      el("count").textContent = "0 results";
      const help = route === "graph" ? "Enter an exact reference such as indicator drift." : "Try fewer keywords.";
      el("results").append(node("p", "No matching passages. " + help, "empty"));
      return;
    }
    el("count").textContent = rows.length + (rows.length === 1 ? " result" : " results") +
      "  ·  " + result.release.toUpperCase();
    rows.forEach((row, i) => {
      const button = node("button", "", "passage");
      const label = result.path.length ? (["See also", "Definition"][i] || row.file) : row.file;
      button.append(node("span", label + "  /  " + locationText(row), "overline"),
                    node("span", row.quote, "quote"), node("span", "›", "arrow"));
      button.addEventListener("click", () => inspect(result, row, button, true));
      el("results").append(button);
    });
    inspect(result, rows[0], el("results").firstChild, false);
  } catch {
    if (sequence === request) {
      el("count").textContent = "Unavailable";
      el("results").replaceChildren(node("p", "Search failed. Check the local service and retry.", "empty"));
    }
  }
}

el("search").addEventListener("submit", event => {
  event.preventDefault();
  if (input.value.trim()) search();
  else {
    input.setCustomValidity("Enter a search term.");
    input.reportValidity();
  }
});
input.addEventListener("input", () => {
  input.setCustomValidity("");
  if (!input.value.trim()) {
    ++sequence;
    el("count").textContent = "";
    el("results").replaceChildren(node("p", "Enter a search term.", "empty"));
    clearCitation("Select a passage to check its source.");
  }
});
for (const button of document.querySelectorAll("nav button")) {
  button.addEventListener("click", () => {
    method.value = button.dataset.route || "lexical";
    input.value = button.dataset.query;
    input.setCustomValidity("");
    search();
  });
}
search();
