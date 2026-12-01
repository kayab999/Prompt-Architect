import test from 'node:test';
import assert from 'node:assert/strict';

import {
  buildModelData,
  pickModelForProvider,
  providerLabel
} from '../src/lib/modelFilter.ts';

const RAW = [
  { id: 'qwen2.5:0.5b', provider: 'ollama', requires_api_key: false },
  { id: 'deepseek-r1:1.5b', provider: 'ollama', requires_api_key: false },
  { id: 'openai/gpt-oss-20b', provider: 'groq', requires_api_key: true },
  { id: 'llama-3.3-70b-versatile', provider: 'groq', requires_api_key: true }
];

test('Ollama provider exposes only Ollama models', () => {
  const data = buildModelData(RAW);
  assert.equal(providerLabel('ollama'), 'Ollama Local');
  assert.deepEqual(data.models['Ollama Local'], [
    'qwen2.5:0.5b',
    'deepseek-r1:1.5b'
  ]);
});

test('Groq provider exposes only Groq models', () => {
  const data = buildModelData(RAW);
  assert.equal(providerLabel('groq'), 'Groq Cloud');
  assert.deepEqual(data.models['Groq Cloud'], [
    'openai/gpt-oss-20b',
    'llama-3.3-70b-versatile'
  ]);
});

test('Ollama → Groq switch never keeps an Ollama model', () => {
  const data = buildModelData(RAW);
  const selected = pickModelForProvider(
    data.models['Groq Cloud'],
    'qwen2.5:0.5b'
  );
  assert.ok(data.models['Groq Cloud'].includes(selected));
  assert.ok(!data.models['Ollama Local'].includes(selected));
});

test('Groq → Ollama switch never keeps a Groq model', () => {
  const data = buildModelData(RAW);
  const selected = pickModelForProvider(
    data.models['Ollama Local'],
    'openai/gpt-oss-20b'
  );
  assert.ok(data.models['Ollama Local'].includes(selected));
  assert.ok(!data.models['Groq Cloud'].includes(selected));
  // Historical default is preferred when present.
  assert.equal(selected, 'deepseek-r1:1.5b');
});

test('current model is kept when it belongs to the provider', () => {
  assert.equal(
    pickModelForProvider(['a', 'b', 'c'], 'b'),
    'b'
  );
});

test('empty provider list yields an empty selection, never an invented model', () => {
  assert.equal(pickModelForProvider([], 'qwen2.5:0.5b'), '');
  assert.deepEqual(buildModelData([]), {
    providers: [],
    families: {},
    models: {}
  });
});
