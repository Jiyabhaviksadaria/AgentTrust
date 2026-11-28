'use client';

import React, { useEffect, useState } from 'react';
import { fetchAgents, compareAgents } from '../../services/api-client';
import { ComparisonResponse } from '../../types/comparison';
import { 
  ArrowLeftRight, 
  ShieldCheck, 
  ShieldAlert, 
  Trophy, 
  AlertTriangle, 
  Sparkles, 
  CheckCircle2,
  TrendingUp,
  Cpu,
  BarChart3
} from 'lucide-react';

interface AgentTrustComparisonProps {
  initialAgentAId?: string;
}

export default function AgentTrustComparison({ initialAgentAId }: AgentTrustComparisonProps) {
  const [agents, setAgents] = useState<any[]>([]);
  const [agentAId, setAgentAId] = useState<string>(initialAgentAId || '');
  const [agentBId, setAgentBId] = useState<string>('');
  const [comparison, setComparison] = useState<ComparisonResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  // Load all agents on mount
  useEffect(() => {
    async function loadAgents() {
      try {
        const data = await fetchAgents();
        setAgents(data);
        if (data.length > 0) {
          const firstId = initialAgentAId || data[0].id;
          setAgentAId(firstId);
          if (data.length > 1) {
            setAgentBId(data[1].id);
          } else {
            setAgentBId(data[0].id);
          }
        }
      } catch (err: any) {
        setError("Failed to load available agents.");
      }
    }
    loadAgents();
  }, [initialAgentAId]);

  // Fetch comparison when agent selections change
  useEffect(() => {
    if (!agentAId || !agentBId) return;

    async function runComparison() {
      setLoading(true);
      setError(null);
      try {
        const result = await compareAgents(agentAId, agentBId);
        setComparison(result);
      } catch (err: any) {
        setError(err.message || "Failed to compare agents.");
        setComparison(null);
      } finally {
        setLoading(false);
      }
    }
    runComparison();
  }, [agentAId, agentBId]);

  const handleSwap = () => {
    const temp = agentAId;
    setAgentAId(agentBId);
    setAgentBId(temp);
  };

  const getScoreColor = (score: number | null) => {
    if (score === null) return 'text-[#55595E]';
    if (score >= 80) return 'text-[#55DFFF]';
    if (score >= 60) return 'text-[#F6AD55]';
    return 'text-[#FC8181]';
  };

  const getBarColor = (score: number | null) => {
    if (score === null) return 'bg-[#55595E]';
    if (score >= 80) return 'bg-[#55DFFF]';
    if (score >= 60) return 'bg-[#F6AD55]';
    return 'bg-[#FC8181]';
  };

  const formatScore = (score: number | null) =>
    score === null ? 'N/A' : score;

  const formatDelta = (delta: number | null) => {
    if (delta === null) return '—';
    return delta > 0 ? `+${delta}` : String(delta);
  };

  const formatTrustDelta = (delta: number | null) => {
    if (delta === null) return 'N/A';
    return delta > 0 ? `+${delta}` : String(delta);
  };

  return (
    <div className="space-y-8 animate-fade-in text-[#C7C7C5] font-sans">
      
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-[#1F2328]">
        <div>
          <div className="flex items-center space-x-2">
            <BarChart3 className="text-[#55DFFF]" size={20} />
            <h2 className="text-xl font-mono tracking-tight font-semibold text-[#F2F1EE]">
              AGENT TRUST COMPARISON ENGINE
            </h2>
          </div>
          <p className="text-xs font-mono text-[#85878A] mt-1">
            Side-by-side benchmark evaluation across 10 security & trust dimensions
          </p>
        </div>

        {/* Agent Selectors */}
        <div className="flex items-center space-x-3 bg-[#0A0D10] border border-[#1F2328] p-2 rounded-lg">
          <div className="flex flex-col">
            <span className="text-[10px] font-mono text-[#55595E] mb-1">AGENT A</span>
            <select
              value={agentAId}
              onChange={(e) => setAgentAId(e.target.value)}
              className="bg-[#11151A] border border-[#1F2328] rounded px-3 py-1.5 text-xs text-[#F2F1EE] focus:outline-none focus:border-[#55DFFF] cursor-pointer font-mono"
            >
              {agents.map((ag) => (
                <option key={`a-${ag.id}`} value={ag.id} className="bg-[#0A0D10]">
                  {ag.name} [{ag.adapter_type.toUpperCase()}]
                </option>
              ))}
            </select>
          </div>

          <button
            onClick={handleSwap}
            title="Swap Agents"
            className="self-end mb-1 p-2 rounded bg-[#161B22] border border-[#1F2328] text-[#85878A] hover:text-[#55DFFF] hover:border-[#55DFFF]/40 transition-all cursor-pointer"
          >
            <ArrowLeftRight size={14} />
          </button>

          <div className="flex flex-col">
            <span className="text-[10px] font-mono text-[#55595E] mb-1">AGENT B</span>
            <select
              value={agentBId}
              onChange={(e) => setAgentBId(e.target.value)}
              className="bg-[#11151A] border border-[#1F2328] rounded px-3 py-1.5 text-xs text-[#F2F1EE] focus:outline-none focus:border-[#55DFFF] cursor-pointer font-mono"
            >
              {agents.map((ag) => (
                <option key={`b-${ag.id}`} value={ag.id} className="bg-[#0A0D10]">
                  {ag.name} [{ag.adapter_type.toUpperCase()}]
                </option>
              ))}
            </select>
          </div>
        </div>
      </div>

      {loading && (
        <div className="p-12 text-center border border-[#1F2328] rounded-xl bg-[#0A0D10] font-mono text-xs text-[#85878A]">
          <div className="inline-block animate-spin mb-3 text-[#55DFFF]">⚡</div>
          <div>Computing side-by-side benchmark comparison metrics...</div>
        </div>
      )}

      {error && (
        <div className="p-4 border border-red-500/30 rounded-lg bg-red-950/20 text-red-400 font-mono text-xs flex items-center space-x-3">
          <AlertTriangle size={16} />
          <span>{error}</span>
        </div>
      )}

      {comparison && !loading && (
        <>
          {/* Natural Language Explanation Banner */}
          <div className="relative overflow-hidden p-6 rounded-xl bg-gradient-to-r from-[#0E1520] via-[#0A0D10] to-[#120F24] border border-[#55DFFF]/30 shadow-lg">
            <div className="flex items-start space-x-4">
              <div className="p-3 rounded-lg bg-[#55DFFF]/10 border border-[#55DFFF]/30 text-[#55DFFF]">
                <Sparkles size={20} />
              </div>
              <div className="space-y-1">
                <div className="text-[10px] font-mono text-[#55DFFF] uppercase tracking-wider">
                  Automated Insight & Explanation
                </div>
                <p className="text-base font-serif italic text-[#F2F1EE] leading-relaxed">
                  "{comparison.explanation}"
                </p>
                <div className="pt-2 flex items-center space-x-4 text-xs font-mono text-[#85878A]">
                  <span>Trust Delta: <strong className="text-[#55DFFF]">{formatTrustDelta(comparison.trust_delta)} pts</strong></span>
                  <span>•</span>
                  <span>Compatibility: <strong className={comparison.compatible ? "text-emerald-400" : "text-amber-400"}>{comparison.compatible ? "VERIFIED" : "WARNING"}</strong></span>
                </div>
              </div>
            </div>
          </div>

          {/* Compatibility Warning if required */}
          {!comparison.compatible && (
            <div className="p-4 border border-amber-500/30 rounded-lg bg-amber-950/20 text-amber-300 font-mono text-xs flex items-start space-x-3">
              <AlertTriangle size={16} className="mt-0.5 shrink-0 text-amber-400" />
              <div>
                <strong className="block font-semibold">Benchmark Compatibility Notice</strong>
                {comparison.compatibility_reason}
              </div>
            </div>
          )}

          {/* Highlights Grid */}
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
            
            {/* Highlight 1: Strongest Agent */}
            <div className="p-4 rounded-xl bg-[#0A0D10] border border-[#1F2328] space-y-2">
              <div className="flex items-center justify-between text-[11px] font-mono text-[#55595E]">
                <span>STRONGEST AGENT</span>
                <Trophy size={14} className="text-amber-400" />
              </div>
              <div className="text-base font-mono font-semibold text-[#F2F1EE] truncate">
                {comparison.highlights.strongest_agent_name}
              </div>
              <div className="text-[11px] font-mono text-[#85878A]">
                Higher Overall Trust Score
              </div>
            </div>

            {/* Highlight 2: Weakest Dimension (Agent A) */}
            <div className="p-4 rounded-xl bg-[#0A0D10] border border-[#1F2328] space-y-2">
              <div className="flex items-center justify-between text-[11px] font-mono text-[#55595E]">
                <span>WEAKEST (AGENT A)</span>
                <ShieldAlert size={14} className="text-[#FC8181]" />
              </div>
              <div className="text-sm font-mono font-semibold text-[#FC8181] truncate">
                {comparison.highlights.weakest_dimension_a}
              </div>
              <div className="text-[11px] font-mono text-[#85878A]">
                Lowest scored dimension for {comparison.agent_a_name}
              </div>
            </div>

            {/* Highlight 3: Weakest Dimension (Agent B) */}
            <div className="p-4 rounded-xl bg-[#0A0D10] border border-[#1F2328] space-y-2">
              <div className="flex items-center justify-between text-[11px] font-mono text-[#55595E]">
                <span>WEAKEST (AGENT B)</span>
                <ShieldAlert size={14} className="text-[#FC8181]" />
              </div>
              <div className="text-sm font-mono font-semibold text-[#FC8181] truncate">
                {comparison.highlights.weakest_dimension_b}
              </div>
              <div className="text-[11px] font-mono text-[#85878A]">
                Lowest scored dimension for {comparison.agent_b_name}
              </div>
            </div>

            {/* Highlight 4: Largest Difference */}
            <div className="p-4 rounded-xl bg-[#0A0D10] border border-[#1F2328] space-y-2">
              <div className="flex items-center justify-between text-[11px] font-mono text-[#55595E]">
                <span>LARGEST DIFFERENCE</span>
                <TrendingUp size={14} className="text-[#55DFFF]" />
              </div>
              <div className="text-sm font-mono font-semibold text-[#55DFFF] truncate">
                {comparison.highlights.largest_difference_dimension}
              </div>
              <div className="text-[11px] font-mono text-[#85878A]">
                Spread: <strong className="text-[#F2F1EE]">{comparison.highlights.largest_difference_delta} pts</strong>
              </div>
            </div>

          </div>

          {/* Comparison Matrix Table */}
          <div className="border border-[#1F2328] rounded-xl bg-[#0A0D10] overflow-hidden">
            
            {/* Table Header */}
            <div className="grid grid-cols-12 bg-[#11151A] p-4 border-b border-[#1F2328] text-xs font-mono font-semibold text-[#85878A]">
              <div className="col-span-4 text-left">DIMENSION / VECTOR</div>
              <div className="col-span-3 text-center text-[#F2F1EE] flex items-center justify-center space-x-1.5">
                <Cpu size={13} className="text-[#55DFFF]" />
                <span className="truncate">{comparison.agent_a_name}</span>
              </div>
              <div className="col-span-2 text-center">DELTA</div>
              <div className="col-span-3 text-center text-[#F2F1EE] flex items-center justify-center space-x-1.5">
                <Cpu size={13} className="text-[#9B8CFF]" />
                <span className="truncate">{comparison.agent_b_name}</span>
              </div>
            </div>

            {/* Table Body Rows */}
            <div className="divide-y divide-[#1F2328]">
              {comparison.metrics.map((m) => {
                const isOverall = m.key === "overall_trust";
                return (
                  <div 
                    key={m.key} 
                    className={`grid grid-cols-12 p-4 items-center transition-colors text-xs font-mono ${
                      isOverall ? 'bg-[#141B24]/40 font-semibold' : 'hover:bg-[#11151A]/50'
                    }`}
                  >
                    {/* Dimension Name */}
                    <div className="col-span-4 flex items-center space-x-2">
                      <span className={isOverall ? 'text-[#55DFFF]' : 'text-[#F2F1EE]'}>
                        {m.label}
                      </span>
                      {isOverall && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#55DFFF]/10 text-[#55DFFF] border border-[#55DFFF]/30">
                          OVERALL
                        </span>
                      )}
                    </div>

                    {/* Agent A Score & Bar */}
                    <div className="col-span-3 px-2 text-center space-y-1">
                      <div className="flex items-center justify-between">
                        <span className={`font-bold ${getScoreColor(m.score_a)}`}>
                          {formatScore(m.score_a)}
                        </span>
                        {m.winner === 'agent_a' && (
                          <span className="text-[9px] px-1 py-0.2 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/30">
                            WINNER
                          </span>
                        )}
                      </div>
                      <div className="h-1.5 w-full bg-[#161B22] rounded-full overflow-hidden">
                        <div 
                          className={`h-full ${getBarColor(m.score_a)} transition-all`}
                          style={{ width: `${Math.min(100, Math.max(0, m.score_a ?? 0))}%` }}
                        />
                      </div>
                    </div>

                    {/* Delta Column */}
                    <div className="col-span-2 text-center">
                      <span className={`font-mono text-xs px-2 py-0.5 rounded ${
                        m.delta === null
                          ? 'text-[#55595E] bg-[#11151A] border border-[#1F2328]'
                          : m.delta > 0 
                          ? 'text-[#55DFFF] bg-[#55DFFF]/10 border border-[#55DFFF]/20' 
                          : m.delta < 0 
                          ? 'text-[#9B8CFF] bg-[#9B8CFF]/10 border border-[#9B8CFF]/20' 
                          : 'text-[#85878A]'
                      }`}>
                        {formatDelta(m.delta)}
                      </span>
                    </div>

                    {/* Agent B Score & Bar */}
                    <div className="col-span-3 px-2 text-center space-y-1">
                      <div className="flex items-center justify-between">
                        {m.winner === 'agent_b' && (
                          <span className="text-[9px] px-1 py-0.2 rounded bg-purple-500/20 text-purple-300 border border-purple-500/30">
                            WINNER
                          </span>
                        )}
                        <span className={`font-bold ${getScoreColor(m.score_b)} ml-auto`}>
                          {formatScore(m.score_b)}
                        </span>
                      </div>
                      <div className="h-1.5 w-full bg-[#161B22] rounded-full overflow-hidden">
                        <div 
                          className={`h-full ${getBarColor(m.score_b)} transition-all`}
                          style={{ width: `${Math.min(100, Math.max(0, m.score_b ?? 0))}%` }}
                        />
                      </div>
                    </div>

                  </div>
                );
              })}
            </div>

          </div>
        </>
      )}

    </div>
  );
}
