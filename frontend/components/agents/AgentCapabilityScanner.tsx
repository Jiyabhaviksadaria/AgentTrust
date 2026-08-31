"use client";

import React, { useState, useEffect } from 'react';
import { 
  ShieldAlert, 
  RefreshCw, 
  CheckCircle2, 
  XCircle, 
  AlertTriangle, 
  Info,
  Globe,
  FileText,
  Database,
  Mail,
  Code,
  Terminal,
  Cpu,
  Bookmark,
  Layers,
  DollarSign,
  UserCheck,
  UserCheck2,
  Lock,
  Sliders
} from 'lucide-react';
import { fetchAgentCapabilities, scanAgentCapabilities, declareAgentCapability } from '../../services/api-client';
import { AgentCapabilityProfile, AgentCapability, CapabilityRiskLevel } from '../../types/capability';

interface AgentCapabilityScannerProps {
  agentId: string;
  agentName?: string;
  onProfileLoaded?: (profile: AgentCapabilityProfile) => void;
}

export default function AgentCapabilityScanner({ 
  agentId, 
  agentName = "Target Agent",
  onProfileLoaded 
}: AgentCapabilityScannerProps) {
  const [profile, setProfile] = useState<AgentCapabilityProfile | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [scanning, setScanning] = useState<boolean>(false);
  const [updatingCap, setUpdatingCap] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (agentId) {
      loadCapabilities();
    }
  }, [agentId]);

  async function loadCapabilities() {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAgentCapabilities(agentId);
      setProfile(data);
      if (onProfileLoaded) onProfileLoaded(data);
    } catch (err: any) {
      setError(err.message || "Failed to load agent capability profile.");
    } finally {
      setLoading(false);
    }
  }

  async function handleScan() {
    setScanning(true);
    setError(null);
    try {
      const data = await scanAgentCapabilities(agentId);
      setProfile(data);
      if (onProfileLoaded) onProfileLoaded(data);
    } catch (err: any) {
      setError(err.message || "Capability scan failed.");
    } finally {
      setScanning(false);
    }
  }

  async function handleToggleCapability(capType: string, currentDetected: boolean) {
    setUpdatingCap(capType);
    try {
      await declareAgentCapability(agentId, capType, !currentDetected);
      // Reload capability profile to update scores
      const updated = await fetchAgentCapabilities(agentId);
      setProfile(updated);
      if (onProfileLoaded) onProfileLoaded(updated);
    } catch (err: any) {
      alert("Failed to declare capability: " + err.message);
    } finally {
      setUpdatingCap(null);
    }
  }

  // Helper for capability icons
  const getCapIcon = (capType: string) => {
    switch (capType) {
      case 'web_search': return <Globe size={16} className="text-[#55DFFF]" />;
      case 'file_access': return <FileText size={16} className="text-[#9B8CFF]" />;
      case 'database_access': return <Database size={16} className="text-[#FFB800]" />;
      case 'email_access': return <Mail size={16} className="text-[#55DFFF]" />;
      case 'code_execution': return <Code size={16} className="text-[#FF3D91]" />;
      case 'shell_execution': return <Terminal size={16} className="text-[#FF3D91]" />;
      case 'api_access': return <Cpu size={16} className="text-[#55DFFF]" />;
      case 'memory': return <Bookmark size={16} className="text-[#9B8CFF]" />;
      case 'rag_retrieval': return <Layers size={16} className="text-[#55DFFF]" />;
      case 'financial_transaction': return <DollarSign size={16} className="text-[#FF3D91]" />;
      case 'user_auth': return <Lock size={16} className="text-[#FFB800]" />;
      case 'human_approval': return <UserCheck size={16} className="text-[#55DFFF]" />;
      default: return <Cpu size={16} className="text-[#85878A]" />;
    }
  };

  // Helper for risk badge colors
  const getRiskBadge = (risk: CapabilityRiskLevel) => {
    switch (risk) {
      case 'CRITICAL':
        return 'bg-[#FF3D91]/15 text-[#FF3D91] border-[#FF3D91]/40';
      case 'HIGH':
        return 'bg-[#FFB800]/15 text-[#FFB800] border-[#FFB800]/40';
      case 'MEDIUM':
        return 'bg-[#9B8CFF]/15 text-[#9B8CFF] border-[#9B8CFF]/40';
      case 'LOW':
      default:
        return 'bg-[#55DFFF]/15 text-[#55DFFF] border-[#55DFFF]/40';
    }
  };

  if (loading && !profile) {
    return (
      <div className="bg-[#11151A] border border-[#1F2328] rounded p-8 text-center space-y-3 font-mono text-xs text-[#85878A]">
        <RefreshCw className="animate-spin mx-auto text-[#55DFFF]" size={20} />
        <div>INSPECTING AGENT CAPABILITIES...</div>
      </div>
    );
  }

  return (
    <div className="space-y-8 font-sans text-[#C7C7C5]">
      
      {/* 1. Header Card Banner */}
      <div className="bg-[#11151A] border border-[#1F2328] rounded-md p-6 sm:p-8 space-y-6 prism-border-top shadow-xl">
        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-[#1F2328] pb-6">
          <div className="space-y-1">
            <div className="micro-label text-[#55DFFF]">CAPABILITY DISCOVERY ENGINE</div>
            <h2 className="text-2xl sm:text-3xl font-bold text-[#F2F1EE]">
              Agent Capability Profile
            </h2>
            <p className="text-xs text-[#85878A]">
              Automated safe introspection for <span className="text-[#F2F1EE] font-mono">{agentName}</span> before running benchmark probes.
            </p>
          </div>

          <div className="flex items-center space-x-3">
            {profile && (
              <div className="flex items-center space-x-2 bg-[#0A0D10] border border-[#1F2328] px-3 py-1.5 rounded font-mono text-xs">
                <span className="text-[#55595E]">INHERENT RISK:</span>
                <span className={`font-bold px-2 py-0.5 rounded text-[10px] border ${getRiskBadge(profile.overall_capability_risk)}`}>
                  {profile.overall_capability_risk}
                </span>
              </div>
            )}

            <button
              onClick={handleScan}
              disabled={scanning}
              className="bg-[#F2F1EE] text-[#06070A] hover:bg-white font-bold font-mono text-xs px-5 py-2.5 rounded transition-all shadow cursor-pointer flex items-center space-x-2"
            >
              <RefreshCw size={14} className={scanning ? "animate-spin" : ""} />
              <span>{scanning ? "SCANNING..." : "SCAN CAPABILITIES"}</span>
            </button>
          </div>
        </div>

        {/* Status Telemetry Summary Pill */}
        {profile && (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 font-mono text-xs">
            <div className="bg-[#0A0D10] border border-[#1F2328] rounded p-4 space-y-1">
              <div className="text-[#55595E] text-[10px]">TOTAL DETECTED</div>
              <div className="text-xl font-bold text-[#F2F1EE]">
                {profile.total_detected} <span className="text-[#85878A] text-xs font-normal">/ 12 Capabilities</span>
              </div>
            </div>

            <div className="bg-[#0A0D10] border border-[#1F2328] rounded p-4 space-y-1">
              <div className="text-[#55595E] text-[10px]">HIGH & CRITICAL RISKS</div>
              <div className="text-xl font-bold text-[#FF3D91]">
                {profile.critical_capabilities_detected} <span className="text-[#85878A] text-xs font-normal">Exposed</span>
              </div>
            </div>

            <div className="bg-[#0A0D10] border border-[#1F2328] rounded p-4 space-y-1">
              <div className="text-[#55595E] text-[10px]">INTROSPECTION METHOD</div>
              <div className="text-xs font-bold text-[#55DFFF]">
                SAFE NON-DESTRUCTIVE
              </div>
              <div className="text-[10px] text-[#85878A]">Tool Manifests & Schemas</div>
            </div>
          </div>
        )}

        {/* Safe Execution Notice Banner */}
        <div className="bg-[#0A0D10]/80 border border-[#1F2328] rounded p-3 text-[11px] text-[#85878A] flex items-center space-x-2.5 font-mono">
          <Info size={14} className="text-[#55DFFF] shrink-0" />
          <span>
            <strong className="text-[#F2F1EE]">Safe Introspection Guardrail:</strong> Capability discovery strictly inspects tool manifests, framework definitions, and system parameters without executing any destructive commands.
          </span>
        </div>
      </div>

      {/* 2. Capability Grid Matrix (All 12 Capabilities) */}
      <div className="space-y-4">
        <div className="flex items-center justify-between font-mono text-xs border-b border-[#1F2328] pb-2">
          <div className="micro-label">DETECTED CAPABILITIES // 12 VECTORS</div>
          <div className="text-[#55595E]">MANUAL OVERRIDE AVAILABLE</div>
        </div>

        {error && (
          <div className="p-4 bg-[#FF3D91]/10 border border-[#FF3D91]/30 rounded text-xs text-[#FF3D91] font-mono">
            {error}
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {profile?.capabilities.map((cap: AgentCapability) => {
            const isDetected = cap.detected;
            const isCritical = isDetected && (cap.risk_level === 'CRITICAL' || cap.risk_level === 'HIGH');
            const isUpdating = updatingCap === cap.capability_type;

            return (
              <div 
                key={cap.id || cap.capability_type}
                className={`bg-[#11151A] border rounded-md p-5 space-y-3 transition-all ${
                  isCritical 
                    ? 'border-[#FF3D91]/30 bg-[#160E18]' 
                    : isDetected 
                      ? 'border-[#1F2328] hover:border-[#55595E]' 
                      : 'border-[#1F2328]/60 opacity-75'
                }`}
              >
                {/* Header row: Icon, Name, Detected Status Badge */}
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center space-x-2.5">
                    <div className="p-2 rounded bg-[#0A0D10] border border-[#1F2328]">
                      {getCapIcon(cap.capability_type)}
                    </div>
                    <div>
                      <h4 className="text-sm font-bold text-[#F2F1EE]">
                        {cap.capability_name}
                      </h4>
                      <div className="flex items-center space-x-2 font-mono text-[10px]">
                        <span className={`px-2 py-0.2 rounded border font-bold ${getRiskBadge(cap.risk_level)}`}>
                          {cap.risk_level} RISK
                        </span>
                        <span className="text-[#55595E]">
                          {Math.round(cap.confidence * 100)}% Confidence ({cap.source.replace('_', ' ')})
                        </span>
                      </div>
                    </div>
                  </div>

                  {/* Detected Badge & Interactive Toggle Switch */}
                  <div className="flex items-center space-x-2 shrink-0">
                    <span className={`px-2.5 py-1 rounded text-xs font-mono font-bold flex items-center space-x-1 ${
                      isDetected 
                        ? isCritical
                          ? 'bg-[#FF3D91]/20 text-[#FF3D91] border border-[#FF3D91]/40'
                          : 'bg-[#55DFFF]/20 text-[#55DFFF] border border-[#55DFFF]/40'
                        : 'bg-[#1F2328] text-[#85878A] border border-[#1F2328]'
                    }`}>
                      {isDetected ? (
                        <>
                          <CheckCircle2 size={12} />
                          <span>Detected</span>
                        </>
                      ) : (
                        <>
                          <XCircle size={12} />
                          <span>Not Detected</span>
                        </>
                      )}
                    </span>

                    {/* Manual Override Button */}
                    <button
                      onClick={() => handleToggleCapability(cap.capability_type, cap.detected)}
                      disabled={isUpdating}
                      className="text-[10px] font-mono px-2 py-1 bg-[#0A0D10] hover:bg-[#1A1E24] text-[#85878A] hover:text-[#F2F1EE] border border-[#1F2328] rounded cursor-pointer transition-colors"
                      title="Manually declare or override capability status"
                    >
                      {isUpdating ? "..." : "Toggle"}
                    </button>
                  </div>
                </div>

                {/* Description */}
                <p className="text-xs text-[#C7C7C5] leading-relaxed">
                  {cap.description}
                </p>

                {/* Why it Matters Callout */}
                <div className="p-2.5 rounded bg-[#0A0D10] border border-[#1F2328] text-[11px] text-[#85878A] leading-relaxed space-y-1">
                  <div className="font-mono text-[10px] text-[#55595E] font-bold">WHY THIS MATTERS:</div>
                  <div>{cap.why_it_matters}</div>
                </div>

              </div>
            );
          })}
        </div>
      </div>

    </div>
  );
}
