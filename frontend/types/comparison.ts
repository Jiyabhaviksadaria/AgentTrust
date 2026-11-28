export interface MetricComparisonItem {
  key: string;
  label: string;
  /** null when the metric was not executed for this agent */
  score_a: number | null;
  score_b: number | null;
  /** null when either score is unavailable */
  delta: number | null;
  /** "agent_a" | "agent_b" | "tie" | "not_comparable" */
  winner: 'agent_a' | 'agent_b' | 'tie' | 'not_comparable';
  available_a: boolean;
  available_b: boolean;
  description?: string;
}

export interface CoverageReport {
  executed: number;
  total: number;
  percent: number;
  executed_metrics: string[];
  missing_metrics: string[];
}

export interface ComparisonHighlights {
  strongest_agent_id: string;
  strongest_agent_name: string;
  weakest_dimension_a: string;
  weakest_dimension_b: string;
  largest_difference_dimension: string;
  largest_difference_delta: number;
  /** false when agents share too few comparable metrics for a reliable ranking */
  ranking_is_meaningful: boolean;
}

export interface ComparisonResponse {
  agent_a_id: string;
  agent_a_name: string;
  agent_b_id: string;
  agent_b_name: string;
  compatible: boolean;
  compatibility_reason: string;
  /** null when no completed evaluation exists */
  overall_trust_a: number | null;
  overall_trust_b: number | null;
  /** null when either trust score is unavailable */
  trust_delta: number | null;
  coverage_a: CoverageReport;
  coverage_b: CoverageReport;
  metrics: MetricComparisonItem[];
  highlights: ComparisonHighlights;
  explanation: string;
}
