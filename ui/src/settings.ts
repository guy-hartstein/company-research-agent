import { useCallback, useEffect, useState } from 'react';

export type GatewayId = 'openrouter' | 'trustedrouter';

export interface LLMSettings {
  // Empty until the user picks one, so the server's configuration decides
  gateway: GatewayId | '';
  openrouterApiKey: string;
  model: string;
  trustedrouterApiKey: string;
  trustedrouterModel: string;
}

export interface ServerConfig {
  openrouter_configured: boolean;
  trustedrouter_configured?: boolean;
  openai_configured: boolean;
  default_model: string;
  trustedrouter_default_model?: string;
}

export interface Gateway {
  id: GatewayId;
  name: string;
  keysUrl: string;
  keyPlaceholder: string;
  keySetting: 'openrouterApiKey' | 'trustedrouterApiKey';
  modelSetting: 'model' | 'trustedrouterModel';
  isConfigured: (config: ServerConfig | null) => boolean;
  defaultModel: (config: ServerConfig | null) => string | undefined;
}

// Each gateway keeps its own key and model, so switching never sends one's key to the other
export const GATEWAYS: Record<GatewayId, Gateway> = {
  openrouter: {
    id: 'openrouter',
    name: 'OpenRouter',
    keysUrl: 'https://openrouter.ai/keys',
    keyPlaceholder: 'sk-or-v1-…',
    keySetting: 'openrouterApiKey',
    modelSetting: 'model',
    isConfigured: (config) => !!config?.openrouter_configured,
    defaultModel: (config) => config?.default_model,
  },
  trustedrouter: {
    id: 'trustedrouter',
    name: 'TrustedRouter',
    keysUrl: 'https://trustedrouter.com/console/api-keys?utm_source=company-research-agent',
    keyPlaceholder: 'sk-tr-…',
    keySetting: 'trustedrouterApiKey',
    modelSetting: 'trustedrouterModel',
    isConfigured: (config) => !!config?.trustedrouter_configured,
    defaultModel: (config) => config?.trustedrouter_default_model,
  },
};

export const resolveGateway = (settings: LLMSettings, config: ServerConfig | null): Gateway => {
  if (settings.gateway) return GATEWAYS[settings.gateway];
  const onlyTrustedRouter = !settings.openrouterApiKey.trim()
    && !GATEWAYS.openrouter.isConfigured(config)
    && GATEWAYS.trustedrouter.isConfigured(config);
  return onlyTrustedRouter ? GATEWAYS.trustedrouter : GATEWAYS.openrouter;
};

const STORAGE_KEY = 'company-research:llm-settings';

const readStoredSettings = (): Partial<LLMSettings> => {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) ?? '{}');
  } catch {
    return {};
  }
};

// Settings live only in this browser's localStorage and are sent with each research request
export const useLLMSettings = () => {
  const [settings, setSettings] = useState<LLMSettings>(() => ({
    gateway: '',
    openrouterApiKey: '',
    model: '',
    trustedrouterApiKey: '',
    trustedrouterModel: '',
    ...readStoredSettings(),
  }));

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
    } catch {
      // Storage unavailable (private mode etc.) — settings still work for this session
    }
  }, [settings]);

  const updateSettings = useCallback((patch: Partial<LLMSettings>) => {
    setSettings((previous) => ({ ...previous, ...patch }));
  }, []);

  return [settings, updateSettings] as const;
};
