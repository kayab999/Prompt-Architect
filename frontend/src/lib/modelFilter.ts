/**
 * Pure provider/model selection logic.
 *
 * Extracted from the prompt store so it can be tested without Svelte or a
 * running backend. The store keeps only the reactive wiring; every decision
 * that can silently select an invalid model lives here.
 */

export interface RawModel {
  id: string;
  provider: string;
  requires_api_key?: boolean;
}

export interface ModelData {
  providers: string[];
  families: { [provider: string]: string[] };
  models: { [provider: string]: string[] };
}

/** Map a backend provider id to the label shown in the UI. */
export function providerLabel(provider: string): string {
  return provider === 'ollama' ? 'Ollama Local' : 'Groq Cloud';
}

/**
 * Group the backend model list by provider.
 *
 * Each provider gets its own model list; a model id is only ever listed under
 * its own provider. Providers appear in first-seen order (backend order).
 */
export function buildModelData(rawModels: RawModel[]): ModelData {
  const data: ModelData = { providers: [], families: {}, models: {} };

  rawModels.forEach((entry) => {
    const label = providerLabel(entry.provider);
    if (!data.providers.includes(label)) {
      data.providers.push(label);
      data.families[label] = ['General'];
      data.models[label] = [];
    }
    data.models[label].push(entry.id);
  });

  return data;
}

/**
 * Pick a valid model for the given provider.
 *
 * Keeps `current` when it belongs to the provider. Otherwise prefers the
 * historical defaults, then the first model. Never returns a model from a
 * different provider, and never invents one: an empty list yields "".
 */
export function pickModelForProvider(models: string[], current: string): string {
  if (current && models.includes(current)) return current;
  if (models.includes('deepseek-r1:1.5b')) return 'deepseek-r1:1.5b';
  if (models.includes('tinyllama:latest')) return 'tinyllama:latest';
  return models.length ? models[0] : '';
}
