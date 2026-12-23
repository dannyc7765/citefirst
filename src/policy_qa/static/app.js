"use strict";

const form = document.getElementById("form");
const question = document.getElementById("question");
const button = document.getElementById("button");
const status = document.getElementById("status");
const answer = document.getElementById("answer");
const samples = document.getElementById("samples");
// The owner opens /?test to try the site without being counted as a visitor.
const isTest = new URLSearchParams(location.search).has("test");
// Questions asked since the page was opened, so that they are not suggested again.
const asked = new Set();

// Everything from the server is added as text, never as HTML.
function add(parent, tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  parent.append(element);
  return element;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// "2026-12-12" becomes "Dec 12, 2026", without time zones getting in the way.
function readableDate(iso) {
  const [year, month, day] = iso.split("-").map(Number);
  return MONTHS[month - 1] ? `${MONTHS[month - 1]} ${day}, ${year}` : iso;
}

// Letters and digits only, so that spacing and punctuation don't count as a difference.
function bare(text) {
  return text.replace(/[^\p{L}\p{N}]+/gu, "").toLowerCase();
}

function addLink(parent, page) {
  const link = add(parent, "a", page.title);
  link.href = page.url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  return link;
}

// One numbered source per page section, however many sentences quote it.
function collectSources(sentences) {
  const sources = new Map();
  for (const sentence of sentences) {
    for (const quote of sentence.quotes) {
      const key = `${quote.url} ${quote.title} ${quote.section}`;
      if (!sources.has(key)) {
        sources.set(key, { ...quote, number: sources.size + 1, quotes: [] });
      }
      const texts = sources.get(key).quotes;
      if (!texts.includes(quote.text)) texts.push(quote.text);
    }
  }
  return sources;
}

function addSentence(parent, sentence, sources) {
  const numbers = new Set(
    sentence.quotes.map((q) => sources.get(`${q.url} ${q.title} ${q.section}`).number),
  );
  parent.append(sentence.text);
  for (const number of numbers) {
    parent.append(" ");
    const mark = add(parent, "a", String(number), "cite");
    mark.href = `#source-${number}`;
    mark.setAttribute("aria-label", `Source ${number}`);
  }
}

// The links are always visible. The quotes open on request, without any that the
// answer already shows word for word.
function addSources(sentences, sources) {
  add(answer, "h3", sources.size > 1 ? "Sources" : "Source");
  const list = add(answer, "ol", "", "sources small");
  for (const source of sources.values()) {
    const item = add(list, "li");
    item.id = `source-${source.number}`;
    addLink(item, source);
    const part = source.section.split(" > ").pop();
    if (part !== source.title) item.append(` · ${part}`);
    item.append(" · ");
    add(item, "span", `saved ${readableDate(source.saved)}`, "saved");
  }
  const shown = new Set(sentences.map((sentence) => bare(sentence.text)));
  const details = add(answer, "details");
  add(details, "summary", "Show the official text");
  for (const source of sources.values()) {
    const fresh = source.quotes.filter(
      (text) =>
        !shown.has(bare(text)) &&
        !source.quotes.some((other) => other !== text && bare(other).includes(bare(text))),
    );
    const figure = add(details, "figure");
    for (const text of fresh) add(figure, "blockquote", text);
    const note = fresh.length ? "" : "The answer above uses this page's exact words. ";
    add(figure, "figcaption", `${note}Source ${source.number}: ${source.title}`, "small");
  }
}

function addCalendar(calendar) {
  const note = add(answer, "p", "", "calendar");
  note.append(`${calendar.text} The `);
  addLink(note, calendar);
  note.append(" page refers to it.");
}

function addClosest(result) {
  if (result.closest.length) {
    add(answer, "h3", result.closest.length > 1 ? "Closest pages" : "Closest page");
    for (const page of result.closest) {
      const line = add(answer, "p", "", "closest");
      addLink(line, page);
      const part = page.section.split(" > ").pop();
      if (part !== page.title) line.append(` · ${part}`);
      const details = add(answer, "details");
      add(details, "summary", "Show the official text");
      const figure = add(details, "figure");
      add(figure, "blockquote", page.text);
      add(figure, "figcaption", `Page saved ${readableDate(page.saved)}`, "small");
    }
  }
  if (result.office) {
    const { office } = result;
    add(answer, "h3", "Who to ask");
    const line = add(answer, "p", "", "office");
    add(line, "strong", office.name);
    line.append(`. ${office.help} `);
    if (office.email) {
      add(line, "a", office.email).href = `mailto:${office.email}`;
      line.append(" · ");
    }
    addLink(line, office);
  }
}

function answerAsText(result, sources) {
  const lines = [question.dataset.asked, ""];
  const main = result.sentences.filter((sentence) => !sentence.step);
  const steps = result.sentences.filter((sentence) => sentence.step);
  lines.push(main.map((sentence) => sentence.text).join(" "));
  if (steps.length) lines.push("", "What to do next:", ...steps.map((step) => `- ${step.text}`));
  if (result.calendar) lines.push("", result.calendar.text);
  lines.push("", "Source:");
  for (const source of sources.values()) {
    lines.push(`${source.title} (saved ${readableDate(source.saved)}): ${source.url}`);
  }
  lines.push("", "From CiteFirst, an unofficial student project. Written by AI, so check the source.");
  return lines.join("\n");
}

function addCopy(result, sources) {
  const copy = add(answer, "button", "Copy answer with source", "secondary");
  copy.type = "button";
  copy.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(answerAsText(result, sources));
      status.textContent = "Copied.";
      copy.textContent = "Copied";
    } catch {
      status.textContent = "Could not copy. Select the text instead.";
      copy.textContent = "Could not copy";
    }
    setTimeout(() => (copy.textContent = "Copy answer with source"), 2000);
  });
}

function addFollowUps(questions) {
  const fresh = questions.filter((text) => !asked.has(bare(text)));
  if (!fresh.length) return;
  add(answer, "h3", "Ask next").id = "follow-ups";
  const list = add(answer, "ul", "", "chips");
  list.setAttribute("aria-labelledby", "follow-ups");
  for (const text of fresh) add(add(list, "li"), "button", text, "chip").type = "button";
}

function showAnswer(result) {
  answer.replaceChildren();
  answer.className = `card result ${result.kind}`;
  add(answer, "p", question.dataset.asked, "asked small muted");
  const main = result.sentences.filter((sentence) => !sentence.step);
  const steps = result.sentences.filter((sentence) => sentence.step);
  const sources = collectSources(result.sentences);
  if (!result.answered) add(answer, "h2", result.text, "lead-answer");
  main.forEach((sentence, number) => {
    const line = add(answer, number ? "p" : "h2", "", number ? "more" : "lead-answer");
    addSentence(line, sentence, sources);
    if (sentence.kind === "not_covered") {
      line.classList.add("gap");
      line.append(" The official pages may still cover it.");
    }
  });
  if (steps.length) {
    add(answer, "h3", "What to do next");
    const list = add(answer, "ul", "", "next");
    for (const step of steps) addSentence(add(list, "li"), step, sources);
  }
  if (result.calendar) addCalendar(result.calendar);
  if (result.withheld) {
    const what = result.withheld > 1 ? `${result.withheld} sentences were` : "One sentence was";
    add(answer, "p", `${what} left out because no quote backed it up.`, "small muted");
  }
  if (sources.size) addSources(result.sentences, sources);
  addClosest(result);
  if (result.answered) addCopy(result, sources);
  addFollowUps(result.follow_ups);
  answer.hidden = false;
  answer.focus({ preventScroll: true }); // so that a screen reader starts reading here
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  answer.scrollIntoView({ block: "start", behavior: calm ? "auto" : "smooth" });
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (button.disabled) return;
  button.disabled = true;
  answer.hidden = true;
  document.body.classList.add("has-asked"); // shrinks the intro
  question.dataset.asked = question.value.trim();
  asked.add(bare(question.value));
  status.textContent = "Looking through the pages…";
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(isTest && { "X-CiteFirst-Test": "1" }),
      },
      body: JSON.stringify({ question: question.value }),
    });
    const result = await response.json();
    if (response.ok) {
      status.textContent = "";
      showAnswer(result);
    } else {
      status.textContent = result.detail;
    }
  } catch {
    status.textContent = "Could not reach the site. Please try again.";
  } finally {
    button.disabled = false;
  }
});

// Enter asks, and Shift+Enter starts a new line.
question.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
    event.preventDefault();
    form.requestSubmit();
  }
});

function askFrom(event) {
  if (!event.target.classList.contains("chip")) return;
  question.value = event.target.textContent;
  form.requestSubmit();
}
samples.addEventListener("click", askFrom);
answer.addEventListener("click", askFrom);
