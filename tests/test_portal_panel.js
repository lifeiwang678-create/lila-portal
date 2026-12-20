// Offline test of the new panel renderer with minimal DOM/fetch doubles.
const fs = require("fs");
const vm = require("vm");
const assert = require("assert");
const html = fs.readFileSync(require("path").join(__dirname, "..", "index.html"), "utf8");
const start = html.indexOf("    // No browser-side model requests");
const end = html.indexOf("    applyLanguage();\n    renderPathFilter();", start);
assert(start >= 0 && end > start);
class Element {
  constructor() { this.children = []; this.textContent = ""; this.className = ""; }
  appendChild(child) { this.children.push(child); }
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  addEventListener(type, fn) { this[type] = fn; }
}
const elements = new Map();
const document = {getElementById(id) {
  if (!elements.has(id)) elements.set(id, new Element());
  return elements.get(id);
}, createElement() { return new Element(); }};
let payload = {schema_version:1, status:"not_published", recommendations:[]};
let responseOK = true;
const context = {document, state:{lang:"en"}, fetch: async () => ({ok:responseOK, json:async()=>payload})};
vm.createContext(context);
vm.runInContext(html.slice(start,end), context);
const el = id => document.getElementById("local-agent-"+id);
(async () => {
  await context.loadLocalAgentReport();
  assert.equal(el("badge").textContent, "No published run yet");
  context.state.lang = "zh";
  context.renderLocalAgent();
  assert.equal(el("heading").textContent, "本地 LLM 研究 Agent");
  payload = {schema_version:1,status:"human_approved",published_at:"2026-12-20T00:00:00Z",recommendations:[
    {id:"2612.12345",title:"<b>Literal test title</b>",reason:"Only a mock.",date:"2026-12-19"},
    {id:"javascript:alert(1)",title:"Invalid ID",reason:"Not displayed"}]};
  await context.loadLocalAgentReport();
  assert.equal(el("badge").textContent,"人工审核发布");
  assert.equal(el("report").children.length, 2);
  const card = el("report").children[1];
  assert.equal(card.children[0].textContent,"<b>Literal test title</b>");
  assert.equal(card.children[2].href,"https://arxiv.org/abs/2612.12345");
  context.state.lang = "ja"; context.renderLocalAgent();
  assert.equal(el("badge").textContent,"人による承認済み");
  responseOK = false;
  await context.loadLocalAgentReport();
  assert.equal(el("badge").textContent,"レポート取得不可");
  console.log("Portal panel: initial state, approval result, three languages, bad ID, safe text and fetch failure passed.");
})().catch(e => { console.error(e); process.exit(1); });
