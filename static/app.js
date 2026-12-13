"use strict";

const $ = (selector, parent = document) => parent.querySelector(selector);
const state = { token: "", colors: {}, entries: [], selected: null, analysisText: "", searchTimer: null, loadId: 0 };
const localDate = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
};
const prettyDate = (value) => new Date(`${value}T12:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });
const titleCase = (value) => value.charAt(0).toUpperCase() + value.slice(1);

function element(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { "Content-Type": "application/json", "X-CSRF-Token": state.token, ...(options.headers || {}) },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    let message = body.detail || "Something went wrong. Please try again.";
    if (Array.isArray(message)) message = message.map((item) => item.msg.replace(/^Value error, /, "")).join(" ");
    throw new Error(message);
  }
  return response.status === 204 ? null : response.json();
}

let toastTimer;
function toast(message) {
  $("#toast").textContent = message;
  $("#toast").hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { $("#toast").hidden = true; }, 4000);
}

function renderTimeline(timeline) {
  const container = $("#timeline-chart");
  container.replaceChildren();
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 500 180");
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", "Your average self-reported mood, from 1 to 5, for each of the past 14 days");
  function draw(tag, attributes, text) {
    const node = document.createElementNS(ns, tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    if (text !== undefined) node.textContent = text;
    svg.append(node);
    return node;
  }
  const x = (index) => 30 + index * (450 / 13);
  const y = (rating) => 148 - (rating - 1) * 32;
  for (let rating = 1; rating <= 5; rating++) {
    draw("line", { x1: 30, y1: y(rating), x2: 480, y2: y(rating), class: "chart-grid" });
    draw("text", { x: 10, y: y(rating) + 3, class: "chart-label" }, rating);
  }
  let previous = null;
  timeline.forEach((day, index) => {
    if ([0, 3, 6, 9, 13].includes(index)) draw("text", { x: x(index), y: 174, "text-anchor": "middle", class: "chart-label" }, new Date(`${day.date}T12:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short" }));
    if (day.rating === null) { previous = null; return; }
    if (previous) draw("line", { x1: x(previous.index), y1: y(previous.rating), x2: x(index), y2: y(day.rating), class: "chart-line" });
    const point = draw("circle", { cx: x(index), cy: y(day.rating), r: 5, class: "chart-point" });
    const label = document.createElementNS(ns, "title");
    label.textContent = `${prettyDate(day.date)}: ${day.rating}/5 (${day.entries} entries)`;
    point.append(label);
    previous = { index, rating: day.rating };
  });
  container.append(svg);
  if (!timeline.some((day) => day.rating !== null)) container.append(element("p", "chart-empty", "Add a mood check-in to see your first point."));
}

function renderDistribution(distribution, total) {
  const target = $("#emotion-chart");
  target.replaceChildren();
  const labels = ["joy", "sadness", "love", "anger", "fear", "surprise"];
  if (distribution.uncertain) labels.push("uncertain");
  for (const emotion of labels) {
    const row = element("div", "emotion-row");
    const name = element("span", "emotion-name");
    const dot = element("span", "emotion-dot");
    dot.style.backgroundColor = state.colors[emotion];
    name.append(dot, document.createTextNode(titleCase(emotion)));
    const bar = element("div", "emotion-bar");
    const fill = element("div", "emotion-fill");
    fill.style.width = `${total ? ((distribution[emotion] || 0) / total) * 100 : 0}%`;
    fill.style.backgroundColor = state.colors[emotion];
    bar.append(fill);
    row.append(name, bar, element("span", "emotion-count", distribution[emotion] || 0));
    target.append(row);
  }
}

async function loadSummary() {
  const data = await api(`/api/summary?today=${localDate()}`);
  $("#stat-entries").textContent = data.total_entries.toLocaleString();
  $("#stat-streak").textContent = data.streak;
  $("#stat-words").textContent = data.total_words.toLocaleString();
  $("#stat-emotion").textContent = data.dominant_emotion || "—";
  renderTimeline(data.timeline);
  renderDistribution(data.distribution, data.recent_entries);
}

async function loadEntries() {
  const loadId = ++state.loadId;
  const params = new URLSearchParams({ q: $("#search").value, emotion: $("#emotion-filter").value });
  const data = await api(`/api/entries?${params}`);
  if (loadId !== state.loadId) return;
  state.entries = data.entries;
  const target = $("#entries");
  target.replaceChildren();
  if (!state.entries.length) {
    const empty = element("div", "empty-state");
    empty.append(element("div", "empty-symbol", "✳"), element("h3", "", "Every story starts with a moment."));
    empty.append(element("p", "", params.get("q") || params.get("emotion") ? "No reflections match these filters. Try another search." : "Your reflections will appear here. Begin with whatever is on your mind."));
    const button = element("button", "button secondary", "Write a reflection ↗");
    button.addEventListener("click", openCompose);
    empty.append(button);
    target.append(empty);
    return;
  }
  for (const entry of state.entries) {
    const card = element("button", "entry-card");
    card.type = "button";
    card.setAttribute("aria-label", `Read ${entry.title}`);
    const content = element("div", "entry-main");
    content.append(element("h3", "", entry.title), element("p", "", entry.content));
    content.append(element("div", "entry-meta", `${prettyDate(entry.entry_date)}  ·  ${entry.analysis.word_count} words${entry.user_emotion ? "  ·  Your label" : ""}`));
    const badge = element("span", "entry-badge");
    const dot = element("span", "emotion-dot");
    dot.style.backgroundColor = state.colors[entry.effective_emotion];
    badge.append(dot, document.createTextNode(entry.effective_emotion));
    card.append(element("div", "entry-symbol", "≋"), content, badge, element("span", "entry-arrow", "↗"));
    card.addEventListener("click", () => openDetail(entry));
    target.append(card);
  }
}

function renderAnalysis(target, analysis) {
  target.replaceChildren();
  target.append(element("h3", "analysis-title", analysis.emotion));
  target.append(element("p", "", analysis.message));
  target.append(element("div", "score-label", "RELATIVE MODEL SCORES · NOT EMOTION INTENSITY"));
  const scores = Object.entries(analysis.scores).sort((a, b) => b[1] - a[1]);
  for (const [label, score] of scores) {
    const row = element("div", "score-row");
    const bar = element("progress");
    bar.max = 1;
    bar.value = score;
    bar.setAttribute("aria-label", `${label}: ${(score * 100).toFixed(1)} percent model score`);
    row.append(element("span", "", label), bar, element("span", "", `${Math.round(score * 100)}%`));
    target.append(row);
  }
  if (analysis.signals.length) {
    target.append(element("div", "score-label", `TERMS SUPPORTING ${analysis.candidate.toUpperCase()}`));
    const signals = element("div", "signals");
    analysis.signals.forEach((word) => signals.append(element("span", "", word)));
    target.append(signals);
  }
}

function openCompose() {
  $("#entry-form").reset();
  $("#entry-date").value = localDate();
  $("#entry-date").max = localDate();
  $("#compose-error").textContent = "";
  $("#word-count").textContent = "0 words";
  state.analysisText = "";
  const target = $("#analysis-result");
  target.replaceChildren(element("div", "analysis-placeholder", "◎"), element("h3", "", "Words can reveal patterns."), element("p", "", "Write a few sentences, then choose “Reflect with NLP” to explore the language in your entry."));
  const sample = element("button", "text-link", "Try a sample entry ↗");
  sample.type = "button";
  sample.addEventListener("click", useSample);
  target.append(sample);
  $("#compose-dialog").showModal();
}

function updateWordCount() {
  const text = $("#entry-content").value.trim();
  $("#word-count").textContent = `${text ? text.split(/\s+/).length : 0} words`;
  if (state.analysisText && text !== state.analysisText && !$(".analysis-stale")) $("#analysis-result").append(element("p", "analysis-stale", "Your text changed. Analyze again to refresh this preview; saving always recalculates it."));
}

async function previewAnalysis() {
  const textarea = $("#entry-content");
  if (!textarea.reportValidity()) return;
  const text = textarea.value.trim();
  const button = $("#analyze-button");
  button.disabled = true;
  $("#compose-error").textContent = "";
  try {
    const result = await api("/api/analyze", { method: "POST", body: JSON.stringify({ content: text }) });
    state.analysisText = text;
    renderAnalysis($("#analysis-result"), result);
    updateWordCount();
  } catch (error) { $("#compose-error").textContent = error.message; }
  finally { button.disabled = false; }
}

function useSample() {
  if ($("#entry-content").value.trim() && !confirm("Replace the current draft with a sample entry?")) return;
  $("#entry-title").value = "A small win today";
  $("#entry-content").value = "I feel happy and proud after finishing my project today. I worked hard and finally solved a difficult problem. I am excited about what I can learn next.";
  updateWordCount();
  previewAnalysis();
}

function openDetail(entry) {
  state.selected = entry;
  $("#detail-title").textContent = entry.title;
  $("#detail-date").textContent = prettyDate(entry.entry_date).toUpperCase();
  $("#detail-content").textContent = entry.content;
  $("#detail-rating").textContent = entry.self_rating ? `Your mood check-in: ${entry.self_rating}/5` : "No mood check-in for this entry";
  $("#correction-emotion").value = entry.user_emotion || "";
  $("#detail-error").textContent = "";
  renderAnalysis($("#detail-analysis"), entry.analysis);
  $("#detail-dialog").showModal();
}

function setView(journalOnly) {
  $("#dashboard").hidden = journalOnly;
  $("#overview-nav").classList.toggle("active", !journalOnly);
  $("#journal-nav").classList.toggle("active", journalOnly);
  $("#journal-heading").textContent = journalOnly ? "My journal" : "Recent reflections";
  window.scrollTo({ top: 0, behavior: "smooth" });
}

async function init() {
  $("#today-label").textContent = new Date().toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric", year: "numeric" });
  try {
    const bootstrap = await api("/api/bootstrap");
    state.token = bootstrap.csrf_token;
    state.colors = bootstrap.colors;
    $("#model-mode").textContent = bootstrap.model.demo ? "Educational demo model" : "Custom dataset model";
    $("#model-information").textContent = `Pipeline: ${bootstrap.model.name}\nDataset: ${bootstrap.model.dataset}\nTraining examples: ${bootstrap.model.training_examples}\nModel version: ${bootstrap.model.version}`;
    await Promise.all([loadSummary(), loadEntries()]);
  } catch (error) { toast(`Unable to connect: ${error.message}`); }
}

$("#new-entry").addEventListener("click", openCompose);
$("#hero-write").addEventListener("click", openCompose);
$("#overview-nav").addEventListener("click", () => setView(false));
$("#journal-nav").addEventListener("click", () => setView(true));
$("#model-nav").addEventListener("click", () => $("#model-dialog").showModal());
document.querySelectorAll(".close-dialog").forEach((button) => button.addEventListener("click", () => button.closest("dialog").close()));
$("#entry-content").addEventListener("input", updateWordCount);
$("#analyze-button").addEventListener("click", previewAnalysis);
$("#sample-button").addEventListener("click", useSample);
$("#search").addEventListener("input", () => {
  clearTimeout(state.searchTimer);
  state.searchTimer = setTimeout(() => loadEntries().catch((error) => toast(error.message)), 250);
});
$("#emotion-filter").addEventListener("change", () => loadEntries().catch((error) => toast(error.message)));
$("#entry-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = $("#save-button");
  button.disabled = true;
  $("#compose-error").textContent = "";
  try {
    const rating = $("input[name='rating']:checked");
    await api("/api/entries", { method: "POST", body: JSON.stringify({ title: $("#entry-title").value.trim(), content: $("#entry-content").value.trim(), entry_date: $("#entry-date").value, self_rating: rating ? Number(rating.value) : null }) });
    $("#compose-dialog").close();
    $("#search").value = "";
    $("#emotion-filter").value = "";
    await Promise.all([loadSummary(), loadEntries()]);
    toast("A moment saved. Thank you for showing up for yourself.");
  } catch (error) { $("#compose-error").textContent = error.message; }
  finally { button.disabled = false; }
});
$("#correct-button").addEventListener("click", async () => {
  const button = $("#correct-button");
  button.disabled = true;
  try {
    state.selected = await api(`/api/entries/${state.selected.id}/emotion`, { method: "PATCH", body: JSON.stringify({ emotion: $("#correction-emotion").value || null }) });
    $("#detail-error").textContent = "";
    await Promise.all([loadSummary(), loadEntries()]);
    toast("Your interpretation has been saved.");
  } catch (error) { $("#detail-error").textContent = error.message; }
  finally { button.disabled = false; }
});
$("#delete-button").addEventListener("click", async () => {
  if (!confirm("Permanently delete this reflection? Export a copy first if you want to keep it.")) return;
  const button = $("#delete-button");
  button.disabled = true;
  try {
    await api(`/api/entries/${state.selected.id}`, { method: "DELETE" });
    $("#detail-dialog").close();
    await Promise.all([loadSummary(), loadEntries()]);
    toast("Reflection deleted.");
  } catch (error) { $("#detail-error").textContent = error.message; }
  finally { button.disabled = false; }
});

init();
