"use strict";

const form = document.getElementById("form");
const question = document.getElementById("question");
const button = document.getElementById("button");
const status = document.getElementById("status");
const answer = document.getElementById("answer");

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

function showAnswer(result) {
  answer.replaceChildren();
  if (!result.answered) add(answer, "p", result.text);
  for (const sentence of result.sentences) {
    const supported = sentence.quotes.length > 0;
    const block = add(answer, "div", "", supported ? "sentence" : "sentence unsupported");
    add(block, "p", sentence.text);
    if (!supported) add(block, "p", "No source for this sentence. Check it yourself.", "label");
    for (const quote of sentence.quotes) showQuote(block, quote);
  }
  answer.hidden = false;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  button.disabled = true;
  answer.hidden = true;
  status.textContent = "Looking through the pages…";
  try {
    const response = await fetch("/api/ask", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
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
