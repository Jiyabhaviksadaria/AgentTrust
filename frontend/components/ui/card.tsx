// card.tsx - AgentTrust UI component
import React from "react";

export interface CardProps {
  className?: string;
  children: React.ReactNode;
}

export function Card({ className, children }: CardProps) {
  return (
    <div
      className={`rounded-lg border bg-gray-800 p-6 ${className}`}
    >
      {children}
    </div>
  );
}