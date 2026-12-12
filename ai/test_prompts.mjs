// Node 18+. Run with node ai/test_prompts.mjs from the repository root.
import { readFile } from "node:fs/promises";
import { performance } from "node:perf_hooks";

const address = "2205 NW Market St, Seattle, WA 98107";
const meta = {
  neighborhood: "Ballard",
  district: "District 6",
  council_member: "District 6 — Dan Strauss",
  council_email: "dan.strauss@seattle.gov",
};

async function read(relativePath) {
  try {
    return await readFile(new URL(relativePath, import.meta.url), "utf8");
  } catch {
    throw new Error(`Cannot read ${relativePath} relative to ai/test_prompts.mjs`);
  }
}

function parse(text, label) {
  try {
    return JSON.parse(text);
  } catch {
    throw new Error(`${label} is not valid JSON`);
  }
}

// Keep the header, whitespace, raw schema text and results identical to liveClients.ts.
function userMessage(schemaText, results) {
  return `Address: ${address}\nNeighborhood: ${meta.neighborhood}\nDistrict: ${meta.district}\nCouncil Member: ${meta.council_member}\nCouncil Email: ${meta.council_email}\n\nSchema:\n${schemaText}\n\nTavily Results:\n${JSON.stringify(results, null, 2)}\n\nReturn ONLY valid JSON.`;
}

function check(condition, message) {
  if (!condition) throw new Error(message);
}

function requireFields(value, path, fields) {
  check(value && typeof value === "object" && !Array.isArray(value), `${path} must be an object`);
  for (const field of fields) {
    check(Object.hasOwn(value, field), `${path} is missing ${field}`);
  }
}

function validate(brief, results, schema) {
  const isBrief = !!schema.properties?.cards;
  const cardSchema = isBrief ? schema.properties.cards.items : schema;
  requireFields(brief, "brief", ["neighborhood", "cards", ...(isBrief ? schema.required ?? [] : [])]);
  check(brief.neighborhood === meta.neighborhood, "Unexpected neighborhood");
  check(Array.isArray(brief.cards) && brief.cards.length <= 4, "Expected an array of up to four cards");

  const required = [
    "id", "title", "whats_happening", "why_it_matters", "how_to_act",
    "deadline", "council_member", "project_number", "sources",
  ];
  for (const [i, card] of brief.cards.entries()) {
    const path = `cards[${i}]`;
    requireFields(card, path, [...required, ...(cardSchema?.required ?? [])]);
    for (const field of required) {
      if (field === "sources") continue;
      const value = card[field];
      const allowEmpty = field === "deadline" || field === "project_number";
      check(typeof value === "string" && (allowEmpty || value.trim()), `${path}.${field} must be a string${allowEmpty ? "" : " with text"}`);
    }
    check(card.council_member === meta.council_member, `${path} has the wrong council member`);
    check(card.deadline === "" || /^\d{4}-\d{2}-\d{2}$/.test(card.deadline), `${path} has an invalid deadline`);
    check(Array.isArray(card.sources) && card.sources.length, `${path} needs at least one source`);
    for (const [j, source] of card.sources.entries()) {
      const label = `${path}.sources[${j}]`;
      requireFields(source, label, ["title", "url"]);
      check(typeof source.url === "string" && source.url.trim() &&
        typeof source.title === "string" && source.title.trim() &&
        results.some(r => r.url === source.url && r.title === source.title),
        `${label} must match an input title and URL`);
    }
  }
}

async function main() {
  const apiKey = process.env.ANTHROPIC_API_KEY;
  check(apiKey, "Set ANTHROPIC_API_KEY in the environment before running this test.");
  const [raw, system, schemaText] = await Promise.all([
    read("../data/ballard_tavily_raw.json"),
    read("prompts/extract_brief.md"),
    read("schemas/card.json"),
  ]);
  const { results } = parse(raw, "Tavily fixture");
  check(Array.isArray(results) && results.length, "Expected nonempty Tavily results");
  const schema = parse(schemaText, "Card schema");
  const response = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "x-api-key": apiKey,
      "anthropic-version": "2023-06-01",
    },
    body: JSON.stringify({
      model: process.env.ANTHROPIC_MODEL || "claude-sonnet-5-5",
      max_tokens: 6000,
      system,
      messages: [{ role: "user", content: userMessage(schemaText, results) }],
    }),
    signal: AbortSignal.timeout(60000),
  }).catch(() => { throw new Error("Anthropic request failed or timed out"); });
  check(response.ok, `Anthropic returned HTTP ${response.status}`);
  const message = parse(await response.text(), "Anthropic response");
  check(message.stop_reason !== "max_tokens", "Claude hit the 6000-token output limit");
  const output = message.content?.filter(block => block.type === "text").map(block => block.text).join("");
  const brief = parse(output, "Claude output");
  validate(brief, results, schema);
  const noSpanish = brief.cards.filter(card => !card.es?.title).map(card => card.id);
  if (noSpanish.length) console.warn(`WARN: no Spanish (es) on ${noSpanish.join(", ")}`);
  console.log(`PASS: ${brief.cards.length} card(s) from ${results.length} results`);
  if (!brief.cards.length) console.warn("No items selected. The frontend will fall back to cached data.");
}

const start = performance.now();
try {
  await main();
} catch (error) {
  console.error(`FAIL: ${error.message}`);
  process.exitCode = 1;
} finally {
  console.log(`Elapsed: ${Math.round(performance.now() - start)} ms`);
}
