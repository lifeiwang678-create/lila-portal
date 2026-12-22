"use strict";
const el = id => document.getElementById(id);
const form = el("askform");
const button = el("submit");
const notice = el("notice");
let strategy = "fast";

async function status() {
  try {
    const res = await fetch("/api/status", {cache:"no-store", credentials:"same-origin"});
    if (!res.ok) throw Error("Unavailable");
    const data = await res.json();
    strategy = data.strategy || "agent";
    el("status").textContent = (data.mode==="shared" ? "Lab shared" : "Local only") + " · " + (strategy === "fast" ? "Fast QA" : "Agent search") + " · " + data.chunks + " indexed chunks" +
      (data.extraction_warning_count ? " · " + data.extraction_warning_count + " extraction warnings" : "");
  } catch (_) {
    el("status").textContent = "Index status unavailable";
  }
}

function showNotice(text, error=false) {
  notice.textContent = text;
  notice.classList.toggle("error", error);
}

function sourceCard(item) {
  const card = document.createElement("article"); card.className = "source";
  const title = document.createElement("div"); title.className = "sourceheading";
  const marker = document.createElement("span"); marker.className = "sourceid"; marker.textContent = item.id;
  title.append(marker, document.createTextNode(item.source));
  const locator = document.createElement("div"); locator.className = "locator"; locator.textContent = item.locator;
  const excerpt = document.createElement("p"); excerpt.className = "excerpt"; excerpt.textContent = item.text;
  card.append(title,locator,excerpt); return card;
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  const question = el("question").value.trim();
  if (!question || button.disabled) return;
  button.disabled = true;
  button.textContent = "Researching…";
  el("answerpanel").hidden = true;
  el("answertext").textContent = "";
  el("sources").replaceChildren();
  el("evidencehelp").textContent = "Waiting for cited evidence.";
  showNotice(strategy === "fast" ? "Searching local documents, then requesting one concise model answer. Please wait." : "The local model is choosing document searches. Please wait.");
  let previewShown = false;
  try {
    // Show local search results before waiting for the model. These are not citations yet.
    if (strategy === "fast") {
      try {
        const preview = await fetch("/api/evidence", {
          method:"POST", headers:{"Content-Type":"application/json"},
          credentials:"same-origin", body:JSON.stringify({question}), cache:"no-store"
        });
        if (preview.ok) {
          const data = await preview.json();
          el("sources").replaceChildren(...data.sources.map(sourceCard));
          previewShown = data.sources.length > 0;
          el("evidencehelp").textContent = previewShown ? "Preliminary search results — a generated answer is still pending." : "No preliminary matches.";
          showNotice("Local search complete · " + data.sources.length + " candidate chunks · waiting for the model.");
        }
      } catch (_) { /* Main request can still run. */ }
    }
    const res = await fetch("/api/ask", {
      method:"POST", headers:{"Content-Type":"application/json"},
      credentials:"same-origin", body:JSON.stringify({question}), cache:"no-store"
    });
    let data;
    try { data = await res.json(); } catch (_) { throw Error("Server unavailable. Check the host terminal."); }
    if (!res.ok) throw Error(data.error || "Request failed.");
    el("sources").replaceChildren(...data.sources.map(sourceCard));
    if (data.status === "evidence_only" || data.status === "no_evidence") {
      const reasons = {
        model_timeout: "The model timed out.",
        model_unavailable: "The model request failed.",
        invalid_output: "The model did not return a complete answer.",
        incomplete_output: "The answer was truncated.",
        citation_validation: "The generated answer failed citation validation.",
        no_match: "No matching document evidence was found."
      };
      showNotice((reasons[data.diagnostic] || "No verified model answer.") +
        (data.sources.length ? " Retrieved evidence is available; no generated answer was accepted." : ""), true);
      el("evidencehelp").textContent = data.sources.length ? "Search results only — these are not citations to a generated answer. Read the excerpts or refine the question." : "Try a more specific document term.";
    } else {
      el("answertext").textContent = data.answer;
      el("answerpanel").hidden = false;
      el("evidencehelp").textContent = data.sources.length ? "Verify each source against its original document; citation IDs correspond to text in the answer." : "The agent did not cite any evidence.";
      showNotice("Completed · " + data.search_count + " document searches · " + data.sources.length + " cited chunks" +
        (Number.isInteger(data.model_calls) ? " · " + data.model_calls + " model request" : ""));
    }
  } catch (error) {
    showNotice(error.message || "Unable to complete the request.", true);
    el("evidencehelp").textContent = previewShown ? "Preliminary search results only — no generated answer was accepted." : "No evidence available for this request.";
  } finally {
    button.disabled = false;
    button.textContent = "Ask Knowledge Agent →";
    status();
  }
});
status();
