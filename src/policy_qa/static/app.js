"use strict";

const form = document.getElementById("form");
const question = document.getElementById("question");
const button = document.getElementById("button");
const status = document.getElementById("status");
const answer = document.getElementById("answer");
const samples = document.getElementById("samples");
// The owner opens /?test to try the site without being counted as a visitor.
const isTest = new URLSearchParams(location.search).has("test");

// Everything from the server is added as text, never as HTML.
function add(parent, tag, text, className) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  if (className) element.className = className;
  parent.append(element);
  return element;
}

function showQuote(parent, quote) {
  const figure = add(parent, "figure");
  add(figure, "blockquote", quote.text);
  const caption = add(figure, "figcaption", "", "small");
  const link = add(caption, "a", quote.title);
  link.href = quote.url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  caption.append(` · ${quote.section} · page saved ${quote.saved}`);
}

const LABELS = {
  unsourced: "No source for this sentence. Check it yourself.",
  not_covered: "The search did not find this. The pages may still cover it.",
};

function showAnswer(result) {
  answer.replaceChildren();
  if (!result.answered) add(answer, "p", result.text);
  for (const sentence of result.sentences) {
    const block = add(answer, "div", "", `sentence ${sentence.kind}`);
    add(block, "p", sentence.text);
    if (LABELS[sentence.kind]) add(block, "p", LABELS[sentence.kind], "label");
    for (const quote of sentence.quotes) showQuote(block, quote);
  }
  if (result.closest.length) {
    add(answer, "h2", "Closest pages");
    for (const quote of result.closest) showQuote(answer, quote);
  }
  answer.hidden = false;
  answer.focus(); // so that a screen reader starts reading here
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (button.disabled) return;
  button.disabled = true;
  answer.hidden = true;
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
      showAnswer(result);
      status.textContent = "";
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

samples.addEventListener("click", (event) => {
  if (event.target.tagName !== "BUTTON") return;
  question.value = event.target.textContent;
  form.requestSubmit();
});
