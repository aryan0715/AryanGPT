import React, { useState } from "react";
import { Logo, Btn } from "./Controls";
import { Copy, Download, Check, RotateCcw } from "lucide-react";
import math from "remark-math";
import katex from "rehype-katex";
import "katex/dist/katex.min.css";
import Markdown from "react-markdown";
import gfm from "remark-gfm";
import hljs from "highlight.js/lib/common";
import "highlight.js/styles/github-dark.css";
function Clipboard({ value }) {
  const [copied, set] = useState(false);
  return (
    <Btn
      title="Copy"
      onClick={async () => {
        await navigator.clipboard.writeText(value);
        set(true);
        setTimeout(() => set(false), 1500);
      }}
    >
      {copied ? <Check /> : <Copy />}
    </Btn>
  );
}
function Block({ children }) {
  const code = String(children.props.children),
    lang = children.props.className?.replace("language-", "") || "text";
  const ext =
    {
      python: "py",
      javascript: "js",
      typescript: "ts",
      rust: "rs",
      bash: "sh",
      "c++": "cpp",
      text: "txt",
    }[lang] || lang.replace(/[^a-z0-9]/gi, "");
  return (
    <section className="blockcode">
      <div className="flex items-center px-3 py-1">
        <span className="mr-auto">{lang}</span>
        <Clipboard value={code} />
        <a
          className="icon"
          aria-label="Download code"
          title="Download code"
          download={"aryan." + ext}
          href={"data:text/plain;charset=utf-8," + encodeURIComponent(code)}
        >
          <Download />
        </a>
      </div>
      <pre>
        <code
          dangerouslySetInnerHTML={{
            __html: hljs.highlight(code, {
              language: hljs.getLanguage(lang) ? lang : "plaintext",
            }).value,
          }}
        />
      </pre>
    </section>
  );
}
const components = {
  pre: Block,
  img: () => null,
  a: ({ href, children }) => (
    <a target="_blank" rel="noreferrer" href={href}>
      {children}
    </a>
  ),
};
export default function Turn({ row, busy, retry, edit }) {
  return (
    <article>
      <div className="bubble">
        {row.file?.endsWith(".png") ? (
          <img width="155" src={"/api/images/" + row.file} />
        ) : (
          row.file && <small>Attached text file</small>
        )}
        {row.prompt}
      </div>
      <div className="flex items-center gap-2 mb-3">
        <Logo size={24} />
        <b>AryanGPT</b>
        <small>{row.model}</small>
      </div>
      <div className="prose">
        <Markdown
          remarkPlugins={[gfm, math]}
          rehypePlugins={[
            [katex, { trust: false, maxExpand: 500, maxSize: 10 }],
          ]}
          components={components}
        >
          {row.answer}
        </Markdown>
      </div>
      {row.image && (
        <img
          className="rounded-2xl"
          src={"/api/images/" + row.image}
          alt={row.prompt}
        />
      )}
      {busy && !row.answer && !row.image && (
        <p className="animate-pulse">
          {/FLUX|Z-Image/.test(row.model)
            ? "Rendering locally…"
            : "Thinking locally…"}
        </p>
      )}
      <div className="flex gap-1 items-center mt-2 muted flex-wrap">
        {row.answer && <Clipboard value={row.answer} />}
        {row.image && (
          <>
            <a
              download="AryanGPT.png"
              className="icon"
              title="Save image"
              href={"/api/images/" + row.image}
            >
              <Download />
            </a>
            <button onClick={() => edit(row.image)}>Edit image</button>
          </>
        )}
        {retry && (
          <Btn title="Regenerate" onClick={retry}>
            <RotateCcw />
          </Btn>
        )}
        {row.seconds != null && <small>{row.seconds}s</small>}
        {!!row.tps && <small> · {row.tps} tok/s</small>}
        {row.truncated && <small>Output limit reached</small>}
      </div>
    </article>
  );
}
