"use client";

import React from 'react';
import { ArrowRight } from 'lucide-react';

const BG_VIDEO = 'https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260511_230229_7c9bc431-46cf-489a-948d-e8144d8eb5d4.mp4';

interface HeroSectionProps {
  onOpenDashboard?: (tab?: 'overview' | 'add_agent' | 'eval_wizard') => void;
}

export default function HeroSection({ onOpenDashboard }: HeroSectionProps) {
  return (
    <div className="relative w-full h-[calc(100vh-100px)] overflow-hidden select-none font-sans">
      {/* Background Looping Video */}
      <video
        className="absolute top-0 left-0 w-full h-full object-cover opacity-25 mix-blend-screen filter blur-[1px]"
        autoPlay
        muted
        loop
        playsInline
        src={BG_VIDEO}
      />

      {/* Dark Gradient Overlay for optimal text legibility */}
      <div className="absolute inset-0 bg-gradient-to-t from-[#06070A] via-[#06070A]/50 to-transparent pointer-events-none" />

      {/* Hero Content (Positioned strictly at bottom-left side where it originally was) */}
      <div className="absolute bottom-0 left-0 z-20 px-6 sm:px-12 pb-12 sm:pb-16 max-w-2xl text-left space-y-6">
        {/* AgentTrust Tagline Pill */}
        <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded bg-[#11151A]/80 text-[#C7C7C5] text-xs font-mono border border-[#1F2328] shadow-sm">
          <span className="w-1.5 h-1.5 rounded-full bg-[#55DFFF]" />
          <span className="font-bold text-[#F2F1EE]">AGENTTRUST</span>
          <span className="text-[#55595E]">//</span>
          <span>SYSTEM 01 · SECURITY ENGINE</span>
        </div>

        <h1 className="text-[#F2F1EE] text-4xl sm:text-5xl lg:text-6xl font-bold leading-tight tracking-tight">
          Secure Every Agent. <br />
          <span className="font-editorial-italic font-normal text-[#85878A]">
            Trust Every Decision.
          </span>
        </h1>

        <p className="text-[#85878A] text-sm sm:text-base leading-relaxed max-w-xl font-normal">
          Protect your AI agents from prompt injection, security threats, and unreliable behavior. AgentTrust evaluates agent security, measures reliability, and delivers actionable risk insights to build safer, more trustworthy AI systems.
        </p>

        {/* Buttons Row */}
        <div className="flex flex-wrap items-center gap-4 pt-2 font-mono text-xs">
          <button
            onClick={() => onOpenDashboard && onOpenDashboard('overview')}
            className="bg-[#F2F1EE] text-[#06070A] font-bold px-7 py-3.5 rounded hover:bg-white transition-all shadow-md flex items-center gap-2 group cursor-pointer"
          >
            <span>START RESEARCH</span>
            <ArrowRight size={14} className="group-hover:translate-x-0.5 transition-transform" />
          </button>
          <button
            onClick={() => onOpenDashboard && onOpenDashboard('eval_wizard')}
            className="bg-[#11151A] text-[#F2F1EE] font-bold px-7 py-3.5 rounded hover:bg-[#101318] transition-all border border-[#1F2328] cursor-pointer"
          >
            SYSTEM OVERVIEW
          </button>
        </div>
      </div>
    </div>
  );
}
