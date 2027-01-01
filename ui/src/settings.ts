import { useCallback, useEffect, useState } from 'react';

export interface LLMSettings {
  provider: 'openrouter' | 'xindu';
  xinduApiKey: string;
  xinduModel: string;
  openrouterApiKey: string;
  model: string;
}

export interface ServerConfig {
  openrouter_configured: boolean;
  openai_configured: boolean;
  default_model: string;
}

const STORAGE_KEY = 'company-research:llm-settings';

const readStoredSettings = (): Partial<LLMSettings> => {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}');
  } catch {
    return {};
  }
};

// Preserve existing OpenRouter settings. A Xindu key and its model selection live only in memory.
export const useLLMSettings = () => {
  const [settings, setSettings] = useState<LLMSettings>(() => ({
    openrouterApiKey: '',
    model: '',
    provider: 'openrouter',
    ...readStoredSettings(),
    xinduApiKey: '',
    xinduModel: '',
  }));

  useEffect(() => {
    try {
      const { provider, openrouterApiKey, model } = settings;
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ provider, openrouterApiKey, model }));
    } catch {
      // Storage unavailable (private mode etc.) — settings still work for this session
    }
  }, [settings]);

  const updateSettings = useCallback((patch: Partial<LLMSettings>) => {
    setSettings((previous) => ({ ...previous, ...patch }));
  }, []);

  return [settings, updateSettings] as const;
};
