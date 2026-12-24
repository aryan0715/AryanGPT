import React from "react";
export function Logo({ size = 30 }) {
  return (
    <svg aria-hidden width={size} height={size} viewBox="0 0 48 48">
      <path fill="#4862f7" d="M3 40 22 6q2-4 4 0l6 11-13 23Z" />
      <path fill="#8294ff" d="m25 36 9-16 11 20H28Z" />
      <path fill="#253aba" d="m25 36 9-16-4 20Z" />
    </svg>
  );
}
export function Btn({ title, children, ...props }) {
  return (
    <button className="icon" title={title} aria-label={title} {...props}>
      {children}
    </button>
  );
}
