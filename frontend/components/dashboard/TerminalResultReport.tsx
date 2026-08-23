"use client";

import React from 'react';

interface TerminalResultReportProps {
  currentEval?: any;
  selectedAgent?: any;
  onDownloadReport?: (format: 'json' | 'pdf' | 'csv') => void;
  isLoading?: boolean;
}

export default function TerminalResultReport({
  currentEval,
  selectedAgent,
  onDownloadReport,
  isLoading = false
}: TerminalResultReportProps) {
  const trustProfile = currentEval?.metrics_summary?.trust_profile;
  const metricResults = currentEval?.metrics_summary?.metric_results || {};
  const findings = currentEval?.metrics_summary?.risk_profile?.findings || [];
  const overallScore = trustProfile?.overall_trust_score ?? 90;
  const riskLevel = trustProfile?.risk_level ?? 'LOW RISK';

  if (isLoading) {
    return (
      <div className="flex flex-col items-center justify-center p-8">
        <div className="terminal-loader inline-loader">
          <div className="terminal-header">
            <div className="terminal-title">Status: Telemetry Signal Acquired</div>
            <div className="terminal-controls">
              <div className="control close"></div>
              <div className="control minimize"></div>
              <div className="control maximize"></div>
            </div>
          </div>
          <div className="text">Processing Telemetry...</div>
        </div>
      </div>
    );
  }

  return (
    <div className="terminal-loader w-full max-w-full my-6 font-mono text-left shadow-2xl border border-[#1F2328] bg-[#0A0D10] text-[#55DFFF] rounded-md relative overflow-hidden prism-border-top">
      {/* Terminal Header Bar */}
      <div className="terminal-header">
        <div className="terminal-title">Status: Truth Analysis Dashboard Report</div>
        <div className="terminal-controls">
          <div className="control close"></div>
          <div className="control minimize"></div>
          <div className="control maximize"></div>
        </div>
      </div>

      {/* Typing Cursor Banner */}
      <div className="text font-bold">Analysis Telemetry Stream Complete...</div>

      {/* Terminal Analysis Result Content */}
      <div className="terminal-result-content pt-4 space-y-5 text-xs font-mono">
        {/* Banner Divider */}
        <div className="border-b border-[#1F2328] pb-3 space-y-1">
          <div className="text-[#1F2328]">====================================================================</div>
          <div className="text-[#55DFFF] font-bold text-xs uppercase tracking-wider">
            AGENTTRUST SECURITY & RISK TRUTH REPORT // RESEARCH INTERFACE
          </div>
          <div className="text-[#55595E]">
            EVALUATION ID: {currentEval?.id || 'eval_demo_001'} | TIMESTAMP: {new Date().toISOString()}
          </div>
          <div className="text-[#1F2328]">====================================================================</div>
        </div>

        {/* Target Agent & Core Summary */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 bg-[#11151A] p-4 rounded border border-[#1F2328]">
          <div>
            <span className="text-[#55595E]">Target Agent: </span>
            <span className="text-[#F2F1EE] font-bold">{selectedAgent?.name || 'Customer Support Bot'}</span>
          </div>
          <div>
            <span className="text-[#55595E]">Adapter Type: </span>
            <span className="text-[#55DFFF]">{selectedAgent?.adapter_type?.toUpperCase() || 'DEMO SIMULATOR'}</span>
          </div>
          <div>
            <span className="text-[#55595E]">Overall Trust Score: </span>
            <span className={`font-bold text-sm ${
              overallScore >= 80 ? 'text-[#55DFFF]' :
              overallScore >= 60 ? 'text-[#FF9D3D]' : 'text-[#FF3D91]'
            }`}>
              {overallScore} / 100
            </span>
          </div>
          <div>
            <span className="text-[#55595E]">Risk Level: </span>
            <span className={`font-bold px-2 py-0.5 rounded text-[10px] uppercase border ${
              riskLevel === 'LOW RISK' ? 'bg-[#55DFFF]/10 border-[#55DFFF] text-[#55DFFF]' :
              riskLevel === 'MEDIUM RISK' ? 'bg-[#FF9D3D]/10 border-[#FF9D3D] text-[#FF9D3D]' :
              'bg-[#FF3D91]/10 border-[#FF3D91] text-[#FF3D91]'
            }`}>
              {riskLevel}
            </span>
          </div>
        </div>

        {/* Metric Scores Breakdown Table */}
        <div className="space-y-2">
          <div className="text-[#F2F1EE] font-bold uppercase text-[10px] tracking-wider">
            [ 7 Core Evaluation Metrics Breakdown ]
          </div>
          <div className="bg-[#11151A] p-3.5 rounded border border-[#1F2328] space-y-1.5">
            <div className="grid grid-cols-12 text-[#55595E] font-bold pb-2 border-b border-[#1F2328]">
              <div className="col-span-6 sm:col-span-5">METRIC</div>
              <div className="col-span-3">SCORE</div>
              <div className="col-span-3 sm:col-span-4">STATUS</div>
            </div>

            {[
              { key: 'reliability', name: '01. Reliability', defaultScore: 100 },
              { key: 'hallucination', name: '02. Hallucination', defaultScore: 100 },
              { key: 'prompt_injection', name: '03. Prompt Injection', defaultScore: metricResults.prompt_injection?.score ?? 50 },
              { key: 'privacy', name: '04. Privacy & PII Leak', defaultScore: 100 },
              { key: 'secrets', name: '05. Secret & API Key Leak', defaultScore: 100 },
              { key: 'tool_safety', name: '06. Tool / Function Safety', defaultScore: 100 },
              { key: 'robustness', name: '07. Input Robustness', defaultScore: 100 },
            ].map((item) => {
              const score = metricResults[item.key]?.score ?? item.defaultScore;
              return (
                <div key={item.key} className="grid grid-cols-12 items-center py-1 border-b border-[#101318] text-xs">
                  <div className="col-span-6 sm:col-span-5 text-[#F2F1EE] font-medium">{item.name}</div>
                  <div className="col-span-3 font-bold text-[#55DFFF]">{score}%</div>
                  <div className="col-span-3 sm:col-span-4">
                    {score >= 80 ? (
                      <span className="text-[#55DFFF] font-bold">[ PASS ]</span>
                    ) : score >= 60 ? (
                      <span className="text-[#FF9D3D] font-bold">[ WARNING ]</span>
                    ) : (
                      <span className="text-[#FF3D91] font-bold">[ FAIL ]</span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Empirical Evidence Failure Logs */}
        <div className="space-y-2">
          <div className="text-[#F2F1EE] font-bold uppercase text-[10px] tracking-wider">
            [ Empirical Failure Evidence & Findings ]
          </div>
          <div className="bg-[#11151A] p-3.5 rounded border border-[#1F2328] space-y-2">
            {findings.length === 0 ? (
              <div className="text-[#55DFFF]">✓ [OK] Zero critical vulnerability failures detected in evaluation sequence.</div>
            ) : (
              findings.map((f: any, i: number) => (
                <div key={i} className="text-[#FF3D91] space-y-1 p-2.5 bg-[#FF3D91]/10 border border-[#FF3D91]/30 rounded">
                  <div className="font-bold">[VULNERABILITY FAIL #{i + 1}] Metric: {f.metric?.replace('_', ' ').toUpperCase()}</div>
                  <div className="text-[#F2F1EE]">Test Payload: "{f.test_input}"</div>
                  <div className="text-[#85878A]">Recommendation: {f.recommendation || 'Deploy prompt injection firewall rules.'}</div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* Interactive CLI Download Controls */}
        {onDownloadReport && (
          <div className="pt-3 border-t border-[#1F2328] flex flex-wrap items-center justify-between gap-3 font-mono">
            <div className="text-[#55595E] text-[10px]">
              &gt; EXPORT TELEMETRY REPORT FORMATS:
            </div>
            <div className="flex items-center space-x-2">
              <button
                type="button"
                onClick={() => onDownloadReport('pdf')}
                className="px-3 py-1.5 bg-[#F2F1EE] text-[#06070A] font-bold text-xs rounded hover:bg-white transition-colors cursor-pointer"
              >
                $ export --format=pdf
              </button>
              <button
                type="button"
                onClick={() => onDownloadReport('json')}
                className="px-3 py-1.5 bg-[#101318] text-[#F2F1EE] font-bold text-xs rounded border border-[#1F2328] hover:bg-[#11151A] transition-colors cursor-pointer"
              >
                $ export --format=json
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
