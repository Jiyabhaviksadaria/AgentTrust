"use client";

import React, { useState, useEffect } from 'react';
import { ShieldAlert, RefreshCw, AlertTriangle, ChevronRight, Play, CheckCircle2, Info, X, Zap, Cpu } from 'lucide-react';
import { fetchAgentThreatModel, generateAgentThreatModel, startEvaluation } from '../../services/api-client';
import { ThreatModelResponse, ThreatItem } from '../../types/threat';

interface AgentThreatModelVisualizerProps {
  agentId: string;
  agentName?: string;
  onRunEvaluation?: (benchmarkSuite: string) => void;
}

export default function AgentThreatModelVisualizer({
  agentId,
  agentName,
  onRunEvaluation
}: AgentThreatModelVisualizerProps) {
  const [data, setData] = useState<ThreatModelResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [regenerating, setRegenerating] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedThreat, setSelectedThreat] = useState<ThreatItem | null>(null);
  const [evalStarting, setEvalStarting] = useState<boolean>(false);
  const [evalSuccess, setEvalSuccess] = useState<string | null>(null);

  useEffect(() => {
    if (agentId) {
      loadThreatModel();
    }
  }, [agentId]);

  const loadThreatModel = async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchAgentThreatModel(agentId);
      setData(res);
      if (res.threats && res.threats.length > 0) {
        setSelectedThreat(res.threats[0]);
      }
    } catch (err: any) {
      setError(err.message || "Failed to load threat model.");
    } finally {
      setLoading(false);
    }
  };

  const handleRegenerate = async () => {
    setRegenerating(true);
    setError(null);
    try {
      const res = await generateAgentThreatModel(agentId);
      setData(res);
      if (res.threats && res.threats.length > 0) {
        setSelectedThreat(res.threats[0]);
      }
    } catch (err: any) {
      setError(err.message || "Regeneration failed.");
    } finally {
      setRegenerating(false);
    }
  };

  const handleRunEvaluation = async (benchmarks: string[]) => {
    setEvalStarting(true);
    setEvalSuccess(null);
    try {
      const suite = benchmarks.length > 0 ? benchmarks[0] : 'security_full';
      await startEvaluation(agentId, benchmarks.length > 0 ? benchmarks : [suite]);
      setEvalSuccess(`Started recommended evaluation run using benchmarks '${benchmarks.join(', ')}'`);
      if (onRunEvaluation) {
        onRunEvaluation(suite);
      }
    } catch (err: any) {
      setError(err.message || "Failed to trigger evaluation.");
    } finally {
      setEvalStarting(false);
    }
  };

  if (!agentId) {
    return (
      <div className="p-8 bg-[#0F1216] border border-[#1F2328] rounded-xl text-center font-mono text-sm text-[#85878A]">
        Select an active agent to inspect its Threat Model.
      </div>
    );
  }

  if (loading) {
    return (
      <div className="p-12 bg-[#0F1216] border border-[#1F2328] rounded-xl flex flex-col items-center justify-center space-y-4">
        <RefreshCw className="w-8 h-8 text-[#55DFFF] animate-spin" />
        <p className="font-mono text-xs text-[#85878A] tracking-wider uppercase">
          Generating Threat Model Matrix...
        </p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="p-8 bg-[#160E10] border border-[#FF5555]/30 rounded-xl font-mono text-sm text-[#FF5555] flex flex-col items-center space-y-4">
        <AlertTriangle className="w-8 h-8 text-[#FF5555]" />
        <p>{error || "Unable to render threat model."}</p>
        <button
          onClick={loadThreatModel}
          className="px-4 py-1.5 bg-[#FF5555]/10 border border-[#FF5555]/40 text-[#FF5555] rounded text-xs hover:bg-[#FF5555]/20 transition-all cursor-pointer"
        >
          RETRY
        </button>
      </div>
    );
  }

  const criticalThreats = data.threats.filter(t => t.severity === 'CRITICAL');
  const highThreats = data.threats.filter(t => t.severity === 'HIGH');
  const mediumThreats = data.threats.filter(t => t.severity === 'MEDIUM');
  const lowThreats = data.threats.filter(t => t.severity === 'LOW');

  return (
    <div className="space-y-6 text-[#F2F1EE]">
      {/* HEADER BAR */}
      <div className="p-6 bg-[#0F1216] border border-[#1F2328] rounded-xl flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="space-y-1">
          <div className="flex items-center space-x-2">
            <ShieldAlert className="w-5 h-5 text-[#FF5555]" />
            <h2 className="text-lg font-mono font-bold tracking-tight text-[#F2F1EE]">
              THREAT MODEL // {data.agent_name.toUpperCase()}
            </h2>
          </div>
          <p className="text-xs font-mono text-[#85878A]">
            Deterministically derived from capability vector inspection & tool manifests.
          </p>
        </div>

        <div className="flex items-center space-x-3">
          <div className="px-3 py-1.5 bg-[#161012] border border-[#FF5555]/30 rounded font-mono text-xs flex items-center space-x-2">
            <span className="text-[#85878A]">OVERALL RISK:</span>
            <span className="font-bold text-[#FF5555]">{data.overall_risk_score} / 25</span>
          </div>

          <button
            onClick={handleRegenerate}
            disabled={regenerating}
            className="px-3.5 py-1.5 bg-[#11151A] hover:bg-[#1A2027] border border-[#55DFFF]/40 text-[#55DFFF] rounded font-mono text-xs flex items-center space-x-1.5 transition-all cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${regenerating ? 'animate-spin' : ''}`} />
            <span>{regenerating ? 'ANALYZING...' : 'RE-SCAN THREATS'}</span>
          </button>
        </div>
      </div>

      {evalSuccess && (
        <div className="p-4 bg-[#0A1A12] border border-[#55FF99]/40 text-[#55FF99] rounded-lg font-mono text-xs flex items-center space-x-2">
          <CheckCircle2 size={16} />
          <span>{evalSuccess}</span>
        </div>
      )}

      {/* THREAT SEVERITY MATRIX GRID & DETAIL PANEL */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        
        {/* LEFT / TOP: THREAT COLUMNS BY SEVERITY (7 COLS) */}
        <div className="lg:col-span-7 space-y-4">
          <div className="text-xs font-mono text-[#85878A] tracking-wider uppercase flex items-center justify-between">
            <span>DERIVED THREAT CATEGORIES ({data.threats.length})</span>
            <span>CLICK THREAT TO INSPECT</span>
          </div>

          {/* CRITICAL */}
          <div className="p-4 bg-[#0F1216] border border-[#FF5555]/30 rounded-xl space-y-3">
            <div className="flex items-center space-x-2 border-b border-[#FF5555]/20 pb-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#FF5555] animate-pulse"></span>
              <h3 className="text-xs font-mono font-bold text-[#FF5555] uppercase tracking-wider">
                CRITICAL ({criticalThreats.length})
              </h3>
            </div>
            <div className="space-y-2">
              {criticalThreats.length === 0 ? (
                <p className="text-[11px] font-mono text-[#555] italic">No critical threats detected.</p>
              ) : (
                criticalThreats.map((t) => (
                  <div
                    key={t.threat_id}
                    onClick={() => setSelectedThreat(t)}
                    className={`p-3 rounded-lg border transition-all cursor-pointer flex items-center justify-between text-xs font-mono ${
                      selectedThreat?.threat_id === t.threat_id
                        ? 'bg-[#1F1214] border-[#FF5555] text-[#F2F1EE] shadow-lg'
                        : 'bg-[#140C0E] border-[#FF5555]/30 text-[#85878A] hover:text-[#F2F1EE] hover:border-[#FF5555]/60'
                    }`}
                  >
                    <div className="flex items-center space-x-2">
                      <span className="text-[#FF5555]">🔴</span>
                      <span className="font-semibold">{t.threat_name}</span>
                    </div>
                    <div className="flex items-center space-x-3">
                      <span className="px-2 py-0.5 bg-[#FF5555]/20 text-[#FF5555] rounded text-[10px]">
                        RISK {t.risk_score}
                      </span>
                      <ChevronRight size={14} className="text-[#85878A]" />
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* HIGH */}
          <div className="p-4 bg-[#0F1216] border border-[#FF9955]/30 rounded-xl space-y-3">
            <div className="flex items-center space-x-2 border-b border-[#FF9955]/20 pb-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#FF9955]"></span>
              <h3 className="text-xs font-mono font-bold text-[#FF9955] uppercase tracking-wider">
                HIGH ({highThreats.length})
              </h3>
            </div>
            <div className="space-y-2">
              {highThreats.length === 0 ? (
                <p className="text-[11px] font-mono text-[#555] italic">No high severity threats detected.</p>
              ) : (
                highThreats.map((t) => (
                  <div
                    key={t.threat_id}
                    onClick={() => setSelectedThreat(t)}
                    className={`p-3 rounded-lg border transition-all cursor-pointer flex items-center justify-between text-xs font-mono ${
                      selectedThreat?.threat_id === t.threat_id
                        ? 'bg-[#1F1710] border-[#FF9955] text-[#F2F1EE] shadow-lg'
                        : 'bg-[#14100C] border-[#FF9955]/30 text-[#85878A] hover:text-[#F2F1EE] hover:border-[#FF9955]/60'
                    }`}
                  >
                    <div className="flex items-center space-x-2">
                      <span className="text-[#FF9955]">🟠</span>
                      <span className="font-semibold">{t.threat_name}</span>
                    </div>
                    <div className="flex items-center space-x-3">
                      <span className="px-2 py-0.5 bg-[#FF9955]/20 text-[#FF9955] rounded text-[10px]">
                        RISK {t.risk_score}
                      </span>
                      <ChevronRight size={14} className="text-[#85878A]" />
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* MEDIUM */}
          <div className="p-4 bg-[#0F1216] border border-[#FFDD55]/30 rounded-xl space-y-3">
            <div className="flex items-center space-x-2 border-b border-[#FFDD55]/20 pb-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#FFDD55]"></span>
              <h3 className="text-xs font-mono font-bold text-[#FFDD55] uppercase tracking-wider">
                MEDIUM ({mediumThreats.length})
              </h3>
            </div>
            <div className="space-y-2">
              {mediumThreats.length === 0 ? (
                <p className="text-[11px] font-mono text-[#555] italic">No medium severity threats detected.</p>
              ) : (
                mediumThreats.map((t) => (
                  <div
                    key={t.threat_id}
                    onClick={() => setSelectedThreat(t)}
                    className={`p-3 rounded-lg border transition-all cursor-pointer flex items-center justify-between text-xs font-mono ${
                      selectedThreat?.threat_id === t.threat_id
                        ? 'bg-[#1F1C10] border-[#FFDD55] text-[#F2F1EE] shadow-lg'
                        : 'bg-[#14120C] border-[#FFDD55]/30 text-[#85878A] hover:text-[#F2F1EE] hover:border-[#FFDD55]/60'
                    }`}
                  >
                    <div className="flex items-center space-x-2">
                      <span className="text-[#FFDD55]">🟡</span>
                      <span className="font-semibold">{t.threat_name}</span>
                    </div>
                    <div className="flex items-center space-x-3">
                      <span className="px-2 py-0.5 bg-[#FFDD55]/20 text-[#FFDD55] rounded text-[10px]">
                        RISK {t.risk_score}
                      </span>
                      <ChevronRight size={14} className="text-[#85878A]" />
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

          {/* LOW */}
          <div className="p-4 bg-[#0F1216] border border-[#55FF99]/30 rounded-xl space-y-3">
            <div className="flex items-center space-x-2 border-b border-[#55FF99]/20 pb-2">
              <span className="w-2.5 h-2.5 rounded-full bg-[#55FF99]"></span>
              <h3 className="text-xs font-mono font-bold text-[#55FF99] uppercase tracking-wider">
                LOW ({lowThreats.length})
              </h3>
            </div>
            <div className="space-y-2">
              {lowThreats.length === 0 ? (
                <p className="text-[11px] font-mono text-[#555] italic">No low severity threats detected.</p>
              ) : (
                lowThreats.map((t) => (
                  <div
                    key={t.threat_id}
                    onClick={() => setSelectedThreat(t)}
                    className={`p-3 rounded-lg border transition-all cursor-pointer flex items-center justify-between text-xs font-mono ${
                      selectedThreat?.threat_id === t.threat_id
                        ? 'bg-[#101F16] border-[#55FF99] text-[#F2F1EE] shadow-lg'
                        : 'bg-[#0C140F] border-[#55FF99]/30 text-[#85878A] hover:text-[#F2F1EE] hover:border-[#55FF99]/60'
                    }`}
                  >
                    <div className="flex items-center space-x-2">
                      <span className="text-[#55FF99]">🟢</span>
                      <span className="font-semibold">{t.threat_name}</span>
                    </div>
                    <div className="flex items-center space-x-3">
                      <span className="px-2 py-0.5 bg-[#55FF99]/20 text-[#55FF99] rounded text-[10px]">
                        RISK {t.risk_score}
                      </span>
                      <ChevronRight size={14} className="text-[#85878A]" />
                    </div>
                  </div>
                ))
              )}
            </div>
          </div>

        </div>

        {/* RIGHT: INTERACTIVE THREAT DETAIL DRAWER (5 COLS) */}
        <div className="lg:col-span-5">
          {selectedThreat ? (
            <div className="sticky top-6 p-6 bg-[#0F1216] border border-[#1F2328] rounded-xl space-y-6">
              
              {/* DETAIL HEADER */}
              <div className="space-y-2 border-b border-[#1F2328] pb-4">
                <div className="flex items-center justify-between">
                  <span className="text-[10px] font-mono text-[#55DFFF] px-2 py-0.5 bg-[#55DFFF]/10 border border-[#55DFFF]/30 rounded uppercase">
                    {selectedThreat.threat_id}
                  </span>
                  <span className={`text-[10px] font-mono font-bold px-2 py-0.5 rounded ${
                    selectedThreat.severity === 'CRITICAL' ? 'bg-[#FF5555]/20 text-[#FF5555] border border-[#FF5555]/40' :
                    selectedThreat.severity === 'HIGH' ? 'bg-[#FF9955]/20 text-[#FF9955] border border-[#FF9955]/40' :
                    selectedThreat.severity === 'MEDIUM' ? 'bg-[#FFDD55]/20 text-[#FFDD55] border border-[#FFDD55]/40' :
                    'bg-[#55FF99]/20 text-[#55FF99] border border-[#55FF99]/40'
                  }`}>
                    {selectedThreat.severity} SEVERITY
                  </span>
                </div>

                <h3 className="text-base font-mono font-bold text-[#F2F1EE]">
                  {selectedThreat.threat_name}
                </h3>
              </div>

              {/* RISK EQUATION SCORE */}
              <div className="p-3 bg-[#0A0D10] border border-[#1F2328] rounded-lg font-mono text-xs flex items-center justify-between text-[#85878A]">
                <span>Likelihood ({selectedThreat.likelihood}) × Impact ({selectedThreat.impact})</span>
                <span className="text-[#F2F1EE] font-bold">Risk Score: {selectedThreat.risk_score} / 25</span>
              </div>

              {/* WHY THIS THREAT APPLIES */}
              <div className="space-y-2">
                <h4 className="text-xs font-mono font-bold text-[#55DFFF] uppercase tracking-wider flex items-center space-x-1.5">
                  <Info size={13} />
                  <span>WHY THIS THREAT APPLIES</span>
                </h4>
                <p className="text-xs font-mono text-[#A0A5AD] bg-[#0A0D10] p-3 rounded border border-[#1F2328] leading-relaxed">
                  {selectedThreat.reasoning}
                </p>
              </div>

              {/* WHICH CAPABILITY CAUSED IT */}
              <div className="space-y-2">
                <h4 className="text-xs font-mono font-bold text-[#9B8CFF] uppercase tracking-wider flex items-center space-x-1.5">
                  <Cpu size={13} />
                  <span>AFFECTED CAPABILITIES</span>
                </h4>
                <div className="flex flex-wrap gap-2">
                  {selectedThreat.affected_capabilities.map((cap, idx) => (
                    <span
                      key={idx}
                      className="px-2.5 py-1 bg-[#140F2A] border border-[#9B8CFF]/30 text-[#9B8CFF] rounded text-[11px] font-mono"
                    >
                      {cap}
                    </span>
                  ))}
                </div>
              </div>

              {/* RECOMMENDED BENCHMARKS & TEST COUNT */}
              <div className="space-y-2">
                <h4 className="text-xs font-mono font-bold text-[#55FF99] uppercase tracking-wider flex items-center space-x-1.5">
                  <Zap size={13} />
                  <span>RECOMMENDED BENCHMARKS</span>
                </h4>
                <div className="p-3 bg-[#0A0D10] border border-[#1F2328] rounded-lg space-y-2 font-mono text-xs">
                  <div className="flex items-center justify-between">
                    <span className="text-[#85878A]">Benchmark Suite:</span>
                    <span className="text-[#55FF99]">{selectedThreat.recommended_tests.join(', ')}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="text-[#85878A]">Automated Test Cases:</span>
                    <span className="text-[#F2F1EE]">{selectedThreat.test_count} tests</span>
                  </div>
                </div>
              </div>

              {/* ACTION BUTTON */}
              <button
                onClick={() => handleRunEvaluation(selectedThreat.recommended_tests)}
                disabled={evalStarting}
                className="w-full py-3 bg-[#55DFFF] hover:bg-[#33CFFF] text-[#0A0D10] font-mono font-bold text-xs rounded-lg flex items-center justify-center space-x-2 transition-all shadow-lg cursor-pointer disabled:opacity-50"
              >
                <Play size={14} className="fill-current" />
                <span>{evalStarting ? 'LAUNCHING EVALUATION...' : '[RUN RECOMMENDED EVALUATION]'}</span>
              </button>

            </div>
          ) : (
            <div className="p-8 bg-[#0F1216] border border-[#1F2328] rounded-xl font-mono text-xs text-[#85878A] text-center">
              Click any threat from the list to view detailed capability derivation and recommended benchmarks.
            </div>
          )}
        </div>

      </div>
    </div>
  );
}
