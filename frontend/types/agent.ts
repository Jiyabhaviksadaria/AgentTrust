export interface Agent {
  id: string;
  name: string;
  description?: string;
  adapter_type: 'rest' | 'local' | 'demo';
  endpoint_url?: string;
  framework?: string;
  config?: Record<string, any>;
}

export interface AgentCreate {
  name: string;
  description?: string;
  adapter_type: 'rest' | 'local' | 'demo';
  endpoint_url?: string;
  framework?: string;
  config?: Record<string, any>;
  vulnerability_profile?: Record<string, boolean>;
}
