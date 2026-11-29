"use strict";

const get = (id) => document.getElementById(id);
const review = get("review");
const lines = get("lines");
const money = new Intl.NumberFormat("en-IN", {style: "currency", currency: "INR"});
let sampleId = null;
let revision = 0;
let selection = 0;

function node(tag, value, className) {
  const element = document.createElement(tag);
  element.textContent = value;
  if (className) element.className = className;
  return element;
}

async function api(path, bill) {
  const options = bill ? {
    method: "POST",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(bill),
  } : {};
  const response = await fetch("/api/v1/" + path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error?.message || "Please try again.");
  return data;
}

function invalidate() {
  revision += 1;
  get("results").hidden = true;
  get("results-summary").textContent = "";
  get("findings").replaceChildren();
  get("letter-panel").hidden = true;
  get("letter").value = "";
  get("draft").hidden = false;
  get("status").textContent = "";
}

function renumber() {
  [...lines.children].forEach((row, index) => {
    row.querySelector("legend").textContent = "Line " + (index + 1);
    row.querySelector(".remove").setAttribute("aria-label", "Delete line " + (index + 1));
  });
}

function addLine(data = {quantity: 1, section: "medicine"}) {
  const row = get("line-template").content.firstElementChild.cloneNode(true);
  for (const field of row.querySelectorAll("input, select")) {
    if (field.type === "checkbox") field.checked = Boolean(data[field.name]);
    else field.value = data[field.name] ?? "";
  }
  row.addEventListener("input", (event) => {
    if (event.target.name !== "confirmed") row.querySelector("[name=confirmed]").checked = false;
  });
  row.querySelector(".remove").addEventListener("click", () => {
    row.remove();
    renumber();
    invalidate();
    get("add").focus();
  });
  lines.append(row);
  renumber();
  return row;
}

function receipt(bill) {
  const items = node("ul", "", "receipt-items");
  for (const line of bill.lines) {
    const quantity = line.loose ? " loose units" : " billed";
    const price = line.printed_mrp == null ? "" : " · Pack MRP " + money.format(line.printed_mrp);
    items.append(node("li", line.description + " · " + line.quantity + quantity +
      " · " + money.format(line.amount) + price));
  }
  get("receipt").replaceChildren(
    node("h3", "Original sample receipt"),
    node("p", bill.bill_date + " · " + bill.state),
    items,
    node("p", "Printed total " + money.format(bill.printed_total), "receipt-title"),
  );
}

async function loadSample(id) {
  const request = ++selection;
  try {
    const sample = await api("samples/" + id);
    if (selection !== request) return;
    sampleId = id;
    invalidate();
    lines.replaceChildren();
    get("sample-name").textContent = sample.title;
    for (const name of ["bill_date", "state", "printed_total"]) {
      review.elements[name].value = sample.bill[name] ?? "";
    }
    sample.bill.lines.forEach(addLine);
    receipt(sample.bill);
    get("workspace").hidden = false;
    get("review-heading").focus();
  } catch (error) {
    if (selection === request) get("status").textContent = error.message;
  }
}

function readBill() {
  const bill = {lines: []};
  for (const name of ["bill_date", "state", "printed_total"]) {
    bill[name] = name === "printed_total" ? review.elements[name].value || null : review.elements[name].value;
  }
  for (const row of lines.children) {
    const line = {};
    for (const field of row.querySelectorAll("input, select")) {
      line[field.name] = field.type === "checkbox" ? field.checked : field.value || null;
    }
    bill.lines.push(line);
  }
  return bill;
}

function showResults(report) {
  const messages = [report.findings.length
    ? report.findings.length + (report.findings.length === 1 ? " finding" : " findings") + " in this fictional bill."
    : "The demo found no discrepancies in the checked lines."];
  if (report.unmatched.length) messages.push("Unmatched lines " + report.unmatched.join(", ") + ".");
  if (Number(report.estimated_savings) > 0) {
    messages.push("Illustrative savings " + money.format(report.estimated_savings) + ".");
  }
  get("results-summary").textContent = messages.join(" ");
  for (const item of report.findings) {
    const card = node("article", "", "finding");
    const kind = {"Rule breach": "⚑", "Transparency gap": "△", "Legal, but you can pay less": "↓"};
    card.dataset.category = item.category;
    card.append(
      node("p", kind[item.category] + " " + item.category, "finding-tag"),
      node("h3", item.title + (item.line_no ? " · Line " + item.line_no : "")),
      node("p", item.detail),
      node("p", item.caveat),
      node("p", item.source_name + " · " + item.notification_no + " · Effective " +
        item.effective_from + " · Snapshot " + item.snapshot_date, "source-note"),
    );
    get("findings").append(card);
  }
  get("draft").hidden = !report.findings.some((item) => item.rule_id !== "JA-001");
  get("results").hidden = false;
  get("results-heading").focus();
}

review.addEventListener("input", invalidate);
review.addEventListener("submit", async (event) => {
  event.preventDefault();
  invalidate();
  const bill = readBill();
  if (!bill.lines.length || bill.lines.some((line) => !line.confirmed)) {
    get("status").textContent = "Add a line and confirm every line before continuing.";
    return;
  }
  const request = revision;
  try {
    const report = await api("analyses/" + sampleId, bill);
    if (request === revision) showResults(report);
  } catch (error) {
    if (request === revision) get("status").textContent = error.message;
  }
});

get("add").addEventListener("click", () => {
  invalidate();
  addLine().querySelector("input").focus();
});
get("clear").addEventListener("click", () => {
  selection += 1;
  sampleId = null;
  invalidate();
  review.reset();
  lines.replaceChildren();
  get("receipt").replaceChildren();
  get("sample-name").textContent = "";
  get("workspace").hidden = true;
  get("status").textContent = "The working copy was cleared.";
  get("sample-list").querySelector("button")?.focus();
});
get("draft").addEventListener("click", async () => {
  const request = revision;
  try {
    const result = await api("letters/" + sampleId, readBill());
    if (request !== revision || !get("letter-panel").hidden) return;
    get("letter").value = result.letter;
    get("letter-panel").hidden = false;
    get("draft").hidden = true;
    get("letter").focus();
  } catch (error) {
    if (request === revision) get("status").textContent = error.message;
  }
});
get("download").addEventListener("click", () => {
  const file = new Blob([get("letter").value], {type: "text/plain;charset=utf-8"});
  const url = URL.createObjectURL(file);
  const link = document.createElement("a");
  link.href = url;
  link.download = "medifair-sample-letter.txt";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});

async function setup() {
  try {
    const [samples, sources] = await Promise.all([api("samples"), api("sources")]);
    for (const sample of samples) {
      const card = node("article", "", "sample");
      const button = node("button", "Use " + sample.title.toLowerCase(), "secondary");
      button.type = "button";
      button.addEventListener("click", () => loadSample(sample.id));
      card.append(node("h3", sample.title), node("p", sample.summary), button);
      get("sample-list").append(card);
    }
    const source = sources[0];
    get("source-copy").textContent = source.source_name + " · " + source.snapshot_date +
      " · " + source.license + ". " + source.description;
  } catch (error) {
    get("status").textContent = "Samples could not load. Refresh the page to try again.";
  }
}

setup();
