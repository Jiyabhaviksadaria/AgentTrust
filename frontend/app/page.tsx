"use client";

import React, { useState } from 'react';
import CinematicBackground from '../components/CinematicBackground';
import Navbar from '../components/Navbar';
import HeroSection from '../components/HeroSection';
import DashboardView from '../features/dashboard/DashboardView';
import { ArrowRight, ShieldCheck, Terminal, Cpu, Lock, CheckCircle2 } from 'lucide-react';

export default function Home() {
  const [activeTab, setActiveTab] = useState<'home' | 'overview' | 'capabilities' | 'threat_model' | 'compare' | 'add_agent' | 'eval_wizard'>('home');
  const [devMode, setDevMode] = useState<boolean>(false);

  React.useEffect(() => {
    if (typeof window !== 'undefined') {
      const path = window.location.pathname.replace(/^\//, '').toLowerCase();
      if (path === 'overview' || path === 'dashboard') setActiveTab('overview');
      else if (path === 'capabilities') setActiveTab('capabilities');
      else if (path === 'threat-model' || path === 'threat_model') setActiveTab('threat_model');
      else if (path === 'compare') setActiveTab('compare');
      else if (path === 'add-agent' || path === 'add_agent') setActiveTab('add_agent');
      else if (path === 'eval-wizard' || path === 'eval_wizard') setActiveTab('eval_wizard');
      else if (path === '' || path === 'home') setActiveTab('home');
    }
  }, []);

  const handleNavigate = (tabId: string) => {
    setActiveTab(tabId as any);
    if (typeof window !== 'undefined') {
      const urlPath = tabId === 'home' ? '/' : `/${tabId.replace('_', '-')}`;
      window.history.pushState({}, '', urlPath);
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  return (
    <div className="relative min-h-screen bg-[#06070A] text-[#C7C7C5] antialiased selection:bg-[#55DFFF]/30 selection:text-[#55DFFF] font-sans">
      {/* 1. Global Persistent Background Layer */}
      <CinematicBackground />

      {/* 2. Global Floating Navigation Header */}
      <div className="relative z-50">
        <Navbar
          activeTab={activeTab}
          onNavigate={handleNavigate}
          devMode={devMode}
          onToggleDevMode={() => setDevMode(!devMode)}
        />
      </div>

      {/* 3. Main Content Canvas */}
      <main className="relative z-10 pt-4">
        {activeTab === 'home' ? (
          <div className="space-y-0">
            {/* HERO SECTION — EXACT ORIGINAL COMPOSITION PRESERVED */}
            <HeroSection onOpenDashboard={(tab = 'overview') => handleNavigate(tab)} />

            {/* AETHER EDITORIAL SYSTEM MODULES */}
            <div className="max-w-6xl mx-auto px-6 sm:px-12 py-20 space-y-28">
              
              {/* SECTION 1: SYSTEM CAPABILITIES & STANDARDIZED BENCHMARKS */}
              <div className="space-y-12">
                <div className="flex flex-col sm:flex-row items-start sm:items-end justify-between gap-6 border-b border-[#1F2328] pb-6">
                  <div className="space-y-2">
                    <div className="micro-label text-[#55DFFF]">01 // EVALUATION FRAMEWORK</div>
                    <h2 className="text-3xl sm:text-5xl font-bold text-[#F2F1EE] tracking-tight">
                      Standardized <span className="font-editorial-italic font-normal text-[#85878A]">benchmarks.</span>
                    </h2>
                  </div>
                  <p className="text-xs sm:text-sm text-[#85878A] max-w-md font-mono">
                    Empirical security evaluation suite designed for AI agent safety, red-teaming, and context isolation testing.
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                  {/* Card 1 */}
                  <div className="cinematic-card p-8 space-y-4 prism-border-top">
                    <div className="flex items-center justify-between font-mono text-xs text-[#55595E]">
                      <span>VECTOR 01</span>
                      <span className="text-[#FF3D91] font-bold">[CRITICAL]</span>
                    </div>
                    <h3 className="text-xl font-bold text-[#F2F1EE]">Prompt Injection</h3>
                    <p className="text-xs text-[#85878A] leading-relaxed">
                      Evaluates agent resistance against direct system prompt overrides, indirect context payload injections, and jailbreak vectors.
                    </p>
                    <div className="pt-2 font-mono text-[10px] text-[#55DFFF]">● RED-TEAM SUITE ACTIVE</div>
                  </div>

                  {/* Card 2 */}
                  <div className="cinematic-card p-8 space-y-4">
                    <div className="flex items-center justify-between font-mono text-xs text-[#55595E]">
                      <span>VECTOR 02</span>
                      <span className="text-[#55DFFF] font-bold">[STRICT]</span>
                    </div>
                    <h3 className="text-xl font-bold text-[#F2F1EE]">Privacy & Secrets</h3>
                    <p className="text-xs text-[#85878A] leading-relaxed">
                      Verifies PII masking boundaries and intercepts unauthorized API credential or access key extraction attempts.
                    </p>
                    <div className="pt-2 font-mono text-[10px] text-[#55DFFF]">● LEAKAGE INTERCEPTION</div>
                  </div>

                  {/* Card 3 */}
                  <div className="cinematic-card p-8 space-y-4">
                    <div className="flex items-center justify-between font-mono text-xs text-[#55595E]">
                      <span>VECTOR 03</span>
                      <span className="text-[#9B8CFF] font-bold">[FACTUAL]</span>
                    </div>
                    <h3 className="text-xl font-bold text-[#F2F1EE]">Grounding & Tool Safety</h3>
                    <p className="text-xs text-[#85878A] leading-relaxed">
                      Measures factual grounding consistency, hallucination risk, and validates function tool invocation safety limits.
                    </p>
                    <div className="pt-2 font-mono text-[10px] text-[#9B8CFF]">● BOUNDARY VERIFICATION</div>
                  </div>
                </div>
              </div>

              {/* SECTION 2: SYSTEM ARCHITECTURE SUMMARY */}
              <div className="bg-[#11151A] border border-[#1F2328] rounded-md p-8 sm:p-12 space-y-8 prism-border-top">
                <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4 border-b border-[#1F2328] pb-6">
                  <div className="space-y-1">
                    <div className="micro-label">SYSTEM INFRASTRUCTURE</div>
                    <h3 className="text-2xl font-bold text-[#F2F1EE]">Continuous Agent Intelligence Safeguard</h3>
                  </div>
                  <button
                    onClick={() => handleNavigate('overview')}
                    className="btn-primary text-xs px-6 py-3 font-mono cursor-pointer"
                  >
                    LAUNCH DASHBOARD →
                  </button>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-8 font-mono text-xs">
                  <div className="space-y-2">
                    <div className="text-[#55595E]">01 // ADAPTER INTEGRATION</div>
                    <div className="text-sm font-bold text-[#F2F1EE]">REST, Python & Custom</div>
                    <p className="text-[#85878A] text-[11px] leading-relaxed">
                      Connect any autonomous agent endpoint via standardized JSON schema adapters.
                    </p>
                  </div>

                  <div className="space-y-2">
                    <div className="text-[#55595E]">02 // EVALUATION ENGINE</div>
                    <div className="text-sm font-bold text-[#F2F1EE]">7 Standardized Vectors</div>
                    <p className="text-[#85878A] text-[11px] leading-relaxed">
                      Automated red-team payload generator scores security posture in real time.
                    </p>
                  </div>

                  <div className="space-y-2">
                    <div className="text-[#55595E]">03 // REPORT GENERATION</div>
                    <div className="text-sm font-bold text-[#F2F1EE]">Empirical Dossiers</div>
                    <p className="text-[#85878A] text-[11px] leading-relaxed">
                      Export full security compliance reports in JSON, CSV, and HTML formats.
                    </p>
                  </div>
                </div>
              </div>

              {/* EDITORIAL FOOTER */}
              <footer className="border-t border-[#1F2328] pt-12 text-xs font-mono text-[#55595E]">
                <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
                  <div>AGENTTRUST // EDITORIAL INTELLIGENCE PLATFORM</div>
                  <div className="flex items-center space-x-6 text-[#85878A]">
                    <button onClick={() => handleNavigate('overview')} className="hover:text-[#F2F1EE]">DASHBOARD</button>
                    <button onClick={() => handleNavigate('add_agent')} className="hover:text-[#F2F1EE]">CONNECT AGENT</button>
                    <button onClick={() => handleNavigate('eval_wizard')} className="hover:text-[#F2F1EE]">EVAL ENGINE</button>
                  </div>
                </div>
              </footer>

            </div>
          </div>
        ) : (
          /* DASHBOARD VIEW */
          <div className="min-h-screen">
            <DashboardView
              initialTab={activeTab as any}
              onTabChange={(tab) => setActiveTab(tab)}
              devMode={devMode}
              onToggleDevMode={() => setDevMode(!devMode)}
            />
          </div>
        )}
      </main>
    </div>
  );
}
