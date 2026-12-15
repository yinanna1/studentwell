import assert from 'node:assert/strict';
import {readFile, writeFile} from 'node:fs/promises';
import vm from 'node:vm';

const base = 'http://127.0.0.1:18780';
const page = await fetch(base);
assert.equal(page.status, 200);
const html = await page.text();
const directory = html.match(/<script id="directory" type="application\/json">([\s\S]*?)<\/script>/)[1];

const vocabulary = html.match(/<script id="mental-health-vocabulary" type="application\/json">([\s\S]*?)<\/script>/)[1];

const surveyVocabulary = html.match(/<script id="survey-concern-vocabulary" type="application\/json">([\s\S]*?)<\/script>/)[1];

function element() {
  return {
    children: [], events: {}, hidden: true,
    append(child) { this.children.push(child); },
    replaceChildren() { this.children = []; },
    addEventListener(event, callback) { this.events[event] = callback; },
    querySelectorAll() { return []; }
  };
}

const form = element(), input = element(), result = element();
const selectors = {'#directory': {textContent: directory}, '#mental-health-vocabulary': {textContent: vocabulary}, '#survey-concern-vocabulary': {textContent: surveyVocabulary}, '#lookup': form, '#request': input, '#result': result};
const calls = [];
const ctx = vm.createContext({
  location: {protocol: 'http:'},
  document: {querySelector: key => selectors[key], createElement: element},
  fetch: async (path, opts) => {
    const response = await fetch(base + path, opts);
    calls.push(await response.clone().json());
    return response;
  }
});
vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1], ctx);
const tests = [
  ['I’m struggling to organize my course paper.', 'Support you can explore', 'Writing Center consultations'],
  ['I need academic help.', 'What kind of help do you need?'],
  ['I need help paying rent.', 'No match in this directory'],
  ['I need help understanding course material.', 'Support you can explore', 'Peer Tutoring'],
  ['I’m drowning in schoolwork', 'Support you can explore', 'Campus mental health resources'],
  ['I can’t concentrate', 'What kind of help do you need?'],
  ['I feel left out by my classmates', 'Support you can explore', 'Spiritual and related community groups'],
  ['I need a quiet workspace', 'No match in this directory'],
  ['depress', 'Support you can explore', 'Campus mental health resources'],
  ['im depress', 'Support you can explore', 'Campus mental health resources'],
  ['I feel sad', 'Support you can explore', 'Campus mental health resources'],
  ['depress the button', 'No match in this directory'],
  ['im struggling with stress', 'Support you can explore', 'Campus mental health resources'],
  ['I feel burned out and overwhelmed.', 'Support you can explore', 'Campus mental health resources'],
  ['I’m anxious and stressed about my essay.', 'What kind of help do you need?'],
  ['I need to run a stress test.', 'No match in this directory'],
  ['I’m struggling with mental health issure', 'Support you can explore', 'Campus mental health resources']
];
const evaluations = [];
for (const [input, expectedRoute, expectedService] of tests) {
  const startCount = calls.length;
  await ctx.show(input);
  assert.equal(result.children[0].textContent, expectedRoute);
  const actual = calls.length === startCount ? null : calls.at(-1);
  if (expectedService) {
    assert.equal(actual.matches[0].service, expectedService);
    if (expectedService === "Writing Center consultations") assert.ok(actual.reply);
    if (expectedService === 'Campus mental health resources') assert.equal(actual.reply, null);
    if (actual.reply) assert.ok(actual.reply.toLowerCase().includes(expectedService.toLowerCase()));
    const catalog = JSON.parse(await readFile(new URL('../../neo4j/data/services.json', import.meta.url)));
    const service = catalog.services.find(entry => entry.name === expectedService);
    const source = catalog.sources.find(entry => entry.id === service.source_id);
    assert.equal(actual.matches[0].source, source.url);
    assert.equal(actual.matches[0].eligibility, service.eligibility);
    if (actual.reply) assert.ok(result.children.some(node => node.textContent === actual.reply));
    else assert.ok(result.children.some(node => node.textContent === "Live PuppyGraph results · Direct evidence"));
  } else {
    assert.equal(actual, null, 'No graph or model request should run on clarify or unmatched');
  }
  evaluations.push({input, expectedRoute, expectedService, passed: true, actual});
}
console.log(JSON.stringify({cases: evaluations}, null, 2));
await writeFile(new URL('./demo-results.json', import.meta.url), JSON.stringify({cases: evaluations}, null, 2) + '\n');
