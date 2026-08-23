"use client";

import React from 'react';

const BG_VIDEO = 'https://d8j0ntlcm91z4.cloudfront.net/user_38xzZboKViGWJOttwIXH07lWA1P/hf_20260511_230229_7c9bc431-46cf-489a-948d-e8144d8eb5d4.mp4';

export default function CinematicBackground() {
  return (
    <div className="fixed inset-0 pointer-events-none z-0 overflow-hidden select-none bg-[#06070A]">
      {/* Base Canvas */}
      <div className="absolute inset-0 bg-[#06070A]" />

      {/* Looping Video Background Layer (Subtle Blend) */}
      <video
        className="absolute inset-0 w-full h-full object-cover mix-blend-screen opacity-15 filter blur-[1px]"
        autoPlay
        muted
        loop
        playsInline
        src={BG_VIDEO}
      />

      {/* Prismatic Soft Ambient Lighting */}
      <div className="absolute -top-32 -right-32 w-[600px] h-[600px] bg-[#55DFFF]/5 rounded-full blur-[140px] animate-pulse-glow" />
      <div className="absolute top-1/3 -left-40 w-[550px] h-[550px] bg-[#FF3D91]/5 rounded-full blur-[160px] animate-pulse-glow" style={{ animationDelay: '3s' }} />
      <div className="absolute bottom-10 -right-20 w-[450px] h-[450px] bg-[#FF9D3D]/5 rounded-full blur-[150px] animate-pulse-glow" style={{ animationDelay: '5s' }} />

      {/* Editorial Micro-Grid Dot Texture */}
      <div 
        className="absolute inset-0 opacity-40 pointer-events-none" 
        style={{
          backgroundImage: 'radial-gradient(rgba(31, 35, 40, 0.8) 1px, transparent 1px)',
          backgroundSize: '24px 24px'
        }}
      />

      {/* Dark Vignette Overlay */}
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_center,transparent_0%,rgba(6,7,10,0.85)_100%)]" />
    </div>
  );
}
