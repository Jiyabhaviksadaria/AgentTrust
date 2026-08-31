export interface MetricComparisonItem {
  key: string;
  label: string;
  score_a: number;
  score_b: number;
  delta: number;
  winner: 'agent_a' | 'agent_b' | 'tie';
  description?: string;
}

export interface ComparisonHighlights {
  strongest_agent_id: string;
  strongest_agent_name: string;
  weakest_dimension_a: string;
  weakest_dimension_b: string;
  largest_difference_dimension: string;
  largest_difference_delta: number;
}

export interface ComparisonResponse {
  agent_a_id: string;
  agent_a_name: string;
  agent_b_id: string;
  agent_b_name: string;
  compatible: boolean;
  compatibility_reason: string;
  overall_trust_a: number;
  overall_trust_b: number;
  trust_delta: number;
  metrics: MetricComparisonItem[];
  highlights: ComparisonHighlights;
  explanation: string;
}
