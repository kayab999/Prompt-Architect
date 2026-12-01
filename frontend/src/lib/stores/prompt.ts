import { writable, get, derived } from 'svelte/store';
import { app } from './app';
import { addToHistory } from './history';
import {
  buildModelData,
  pickModelForProvider,
  type ModelData,
  type RawModel
} from '$lib/modelFilter';

// Hierarchical model selection stores
export const provider = writable('');
export const family = writable('');
export const model = writable('');

// Prompt and persona stores
export const originalPrompt = writable('');
export const refinedPrompt = writable('');
export const selectedProfileKey = writable<string>('');

// Integrity signing (local tamper-evidence) state for the latest output.
// payload: { timestamp, text_hash, version, signature } — or null if unsigned.
export const integritySignature = writable<Record<string, unknown> | null>(null);
// tri-state: true = backend verified bit-identical text, false = verification
// failed (modified or foreign signature), null = not verified yet.
export const signatureVerified = writable<boolean | null>(null);

// --- Dynamic Template Engine ---
export interface PromptTemplate {
  category: string;
  template: string;
  variables: string[];
  guidelines: string;
  prompt: string;
  version?: number;
  timestamp?: string;
}

export const activeTemplate = writable<PromptTemplate | null>(null);
export const templateVariables = writable<Record<string, string>>({});

export const interpolatedPrompt = derived(
  [activeTemplate, templateVariables],
  ([$template, $vars]) => {
    if (!$template) return '';

    let finalText = $template.template;

    $template.variables.forEach(variable => {
      const value = $vars[variable] || `{${variable}}`;
      const regex = new RegExp(`{${variable}}`, 'g');
      finalText = finalText.replace(regex, value);
    });

    return finalText;
  }
);

// Sincronizar el editor con la interpolación reactiva
interpolatedPrompt.subscribe(value => {
  if (value) originalPrompt.set(value);
});

// Stores for dynamic model data
export const allModelData = writable<ModelData>({ providers: [], families: {}, models: {} });

// Derived stores for dropdown options
export const availableFamilies = derived([provider, allModelData], ([$provider, $allModelData]) => {
  return $provider ? $allModelData.families[$provider] || [] : [];
});

export const availableModels = derived([provider, allModelData], ([$provider, $allModelData]) => {
  return $provider ? $allModelData.models[$provider] || [] : [];
});

// Function to load models from API
export async function loadModels() {
  try {
    const { backendFetch } = await import("$lib/services/backendUrl");
    const res = await backendFetch("/models");
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    const all_models_raw: RawModel[] = data.models || [];

    const newModelData = buildModelData(all_models_raw);
    allModelData.set(newModelData);

    // Set initial provider if not already set
    if (!get(provider)) {
      provider.set(newModelData.providers[0] || "Ollama Local");
    }
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    app.setError(`Failed to load models: ${message}`, true);
  }
}

// REMOVED: old refinePrompt function
/*
export async function refinePrompt() {
  const currentOriginal = get(originalPrompt);
  const currentModel = get(model); // Use the new 'model' store
  const currentIntent = get(selectedIntent);

  if (!currentOriginal || !currentModel) {
    app.setError('Please enter a prompt and select a model.', false);
    return;
  }

  app.setLoading(true);
  app.clearMessages();

  try {
    const refined = await apiRefinePrompt(currentModel, currentOriginal, { intent: currentIntent });
    refinedPrompt.set(refined);
    addToHistory(currentOriginal, refined, currentModel, currentIntent);
    app.setSuccess('Prompt refined successfully!');
  } catch (err) {
    app.setError(err.message, true);
  } finally {
    app.setLoading(false);
  }
}
*/

export function clearAll() {
  originalPrompt.set('');
  refinedPrompt.set('');
  app.clearMessages();
  selectedProfileKey.set(''); // NEW: Clear selected profile too
}

// When the provider changes, keep a valid model selected for that provider.
provider.subscribe(($provider) => {
  const data = get(allModelData);
  const models = ($provider && data.models[$provider]) || [];
  const current = get(model);
  const next = pickModelForProvider(models, current);
  if (next !== current) model.set(next);
});