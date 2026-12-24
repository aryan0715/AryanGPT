import React, { useEffect, useState, useRef } from "react";
import { Logo, Btn } from "./Controls";
import Turn from "./Turn";
import { api, headers, detail } from "./api";
import {
  PanelLeft,
  SquarePen,
  Sun,
  Moon,
  SlidersHorizontal,
  ArrowUp,
  Square,
  Paperclip,
  X,
  Trash2,
  Image,
  Code2,
  Brain,
  ChevronDown,
  MessageSquare,
  Search,
  ArrowUpRight,
  Cpu,
  HardDrive,
  ShieldCheck,
} from "lucide-react";
import "./style.css";

const models = {
  auto: "Auto",
  gpt: "GPT-OSS 20B",
  small: "Qwen Coder 1.5B",
  general: "Qwen3 1.7B",
  zimage: "Z-Image Turbo 6B",
  flux: "FLUX.2 Klein 4B",
  mini: "MiniGPT · Experimental",
};
const ideas = [
  [Code2, "Write code", "Build a Python script that "],
  [Image, "Create an image", "Generate an image of "],
  [Brain, "Solve a problem", "Walk me through this problem step by step: "],
];
export default function App() {
  const [dark, setDark] = useState(localStorage.theme === "dark"),
    [side, setSide] = useState(innerWidth > 780),
    [menu, setMenu] = useState(false),
    [query, setQuery] = useState("");
  const [status, setStatus] = useState({}),
    [chats, setChats] = useState([]),
    [id, setId] = useState(() => crypto.randomUUID()),
    [rows, setRows] = useState([]),
    [live, setLive] = useState(null),
    [error, setError] = useState(""),
    [prompt, setPrompt] = useState(""),
    [file, setFile] = useState(null),
    [options, setOptions] = useState({
      model: "auto",
      context: 4096,
      effort: "low",
      size: 512,
    }),
    [elapsed, setElapsed] = useState(0);
  const stop = useRef(),
    input = useRef(),
    scroll = useRef(),
    follow = useRef(true),
    picker = useRef();
  const refresh = () =>
    api("chats")
      .then(setChats)
      .catch((e) => setError(e.message));
  useEffect(() => {
    refresh();
    const poll = () =>
      api("status")
        .then(setStatus)
        .catch(() => setStatus({}));
    poll();
    const timer = setInterval(poll, 2200);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.theme = dark ? "dark" : "light";
  }, [dark]);
  useEffect(() => {
    if (follow.current) scroll.current.scrollTop = scroll.current.scrollHeight;
  }, [rows, live]);
  function change(key, value) {
    setOptions({ ...options, [key]: value });
  }
  async function open(key) {
    if (live) return;
    try {
      const list = key ? await api("chats/" + key) : [];
      setId(key || crypto.randomUUID());
      setRows(list);
      setPrompt("");
      setFile(null);
      setError("");
      setMenu(false);
      follow.current = true;
      if (innerWidth < 781) setSide(false);
      input.current.focus();
    } catch (e) {
      setError(e.message);
    }
  }
  async function attach(f) {
    if (!f) return;
    if (f.size > 8 * 1024 * 1024) {
      setError("Choose a file under 8 MB.");
      return;
    }
    const reader = new FileReader();
    reader.onerror = () => setError("Could not read this file.");
    reader.onload = () =>
      setFile({
        name: f.name,
        payload: reader.result.split(",")[1],
        kind: f.type.startsWith("image/") ? "image" : "text",
      });
    reader.readAsDataURL(f);
  }
  async function send(old) {
    const text = old?.prompt || prompt.trim();
    if (!text || live) return;
    const controller = new AbortController();
    stop.current = controller;
    const initial = {
      prompt: text,
      answer: "",
      file: old ? old.file : file?.key,
    };
    setError("");
    setMenu(false);
    follow.current = true;
    setLive({ ...initial });
    setElapsed(0);
    const start = Date.now(),
      timer = setInterval(
        () => setElapsed(((Date.now() - start) / 1000).toFixed(1)),
        250,
      );
    try {
      if (!old && file?.payload)
        initial.file = await api("files", {
          kind: file.kind,
          payload: file.payload,
        });
      const r = await fetch("/api/chat", {
        method: "POST",
        headers,
        signal: controller.signal,
        body: JSON.stringify({
          ...options,
          chat: id,
          prompt: text,
          file: initial.file,
          retry: !!old,
        }),
      });
      if (!r.ok) throw Error(detail(await r.json()));
      if (!old) {
        setPrompt("");
        setFile(null);
      } else setRows(rows.slice(0, -1));
      let buffer = "",
        row = { ...initial };
      const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
      while (true) {
        const { done, value: part } = await reader.read();
        if (done) break;
        buffer += part;
        const lines = buffer.split("\n");
        buffer = lines.pop();
        for (const line of lines) {
          const event = JSON.parse(line);
          if (event.error) throw Error(event.error);
          row = { ...row, ...event, answer: row.answer + (event.text || "") };
          setLive(row);
        }
      }
      if (!row.done) throw Error("Connection interrupted.");
    } catch (e) {
      if (e.name !== "AbortError") setError(e.message);
      if (!old) {
        setPrompt(text);
        setFile(
          initial.file
            ? { name: file?.name || "Attachment", key: initial.file }
            : file,
        );
      }
    } finally {
      clearInterval(timer);
      try {
        setRows(await api("chats/" + id));
        await refresh();
      } catch {
        setError("Lost connection to local server.");
      }
      setLive(null);
    }
  }
  useEffect(() => {
    if (!live && innerWidth > 780) input.current?.focus();
  }, [!!live]);
  const empty = !rows.length && !live;
  return (
    <div className="flex h-dvh">
      {side && (
        <>
          <div className="veil" onClick={() => setSide(false)} />
          <aside>
            <div className="flex items-center gap-2 mb-6 px-1">
              <Logo />
              <strong className="text-lg tracking-tight">AryanGPT</strong>
              <div className="ml-auto">
                <Btn title="Hide sidebar" onClick={() => setSide(false)}>
                  <PanelLeft />
                </Btn>
              </div>
            </div>
            <button className="new" disabled={!!live} onClick={() => open()}>
              <SquarePen />
              New chat
            </button>
            <label className="search">
              <Search />
              <input
                placeholder="Search chats"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            <small className="px-3 mt-7 mb-2 font-medium">Recent</small>
            <nav className="grow overflow-auto">
              {!chats.length && (
                <p className="muted px-3 text-sm">No conversations yet</p>
              )}
              {chats
                .filter((x) =>
                  x.title.toLowerCase().includes(query.toLowerCase()),
                )
                .map((x) => (
                  <div
                    key={x.chat}
                    className={"entry " + (id === x.chat ? "active" : "")}
                  >
                    <button disabled={!!live} onClick={() => open(x.chat)}>
                      <MessageSquare />
                      <span className="truncate">{x.title}</span>
                    </button>
                    <Btn
                      title="Delete chat"
                      disabled={!!live}
                      onClick={async () => {
                        if (confirm("Delete this conversation?")) {
                          try {
                            await api("chats/" + x.chat, undefined, "DELETE");
                          } catch (e) {
                            setError(e.message);
                            return;
                          }
                          if (id === x.chat) open();
                          refresh();
                        }
                      }}
                    >
                      <Trash2 />
                    </Btn>
                  </div>
                ))}
            </nav>
            <div className="monitor">
              <div className="flex items-center gap-2">
                <Cpu />
                Unified memory
                <span className="ml-auto">
                  {status.used ?? "–"} / {status.total ?? "–"} GiB
                </span>
              </div>
              <div className="meter">
                <i
                  style={{
                    width: ((status.used / status.total) * 100 || 0) + "%",
                  }}
                />
              </div>
              <div className="flex items-center gap-2">
                <HardDrive />
                Local models
                <span className="ml-auto">
                  {status.models?.length ?? 0} Ollama
                </span>
              </div>
            </div>
          </aside>
        </>
      )}
      <main>
        <header>
          {!side && (
            <>
              <Btn title="Show sidebar" onClick={() => setSide(true)}>
                <PanelLeft />
              </Btn>
              <Btn title="New chat" onClick={() => open()}>
                <SquarePen />
              </Btn>
            </>
          )}
          <div className="select">
            <span>{models[options.model]}</span>
            <ChevronDown />
            <select
              aria-label="Model"
              value={options.model}
              onChange={(e) => change("model", e.target.value)}
            >
              {Object.entries(models).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </div>
          <div className="ml-auto flex gap-3 items-center">
            <small className="status">
              <i className={status.total ? "online" : ""} />
              {status.total ? "On device" : "Disconnected"}
            </small>
            <Btn title="Toggle theme" onClick={() => setDark(!dark)}>
              {dark ? <Sun /> : <Moon />}
            </Btn>
          </div>
        </header>
        <div
          ref={scroll}
          className={"scroll " + (empty ? "empty" : "")}
          onScroll={(e) => {
            const t = e.target;
            follow.current = t.scrollHeight - t.scrollTop - t.clientHeight < 85;
          }}
        >
          {!empty && (
            <div className="wrap">
              {rows.map((row, i) => (
                <Turn
                  key={row.id}
                  row={row}
                  edit={(key) => {
                    setFile({ key, name: "Generated image" });
                    change("model", "flux");
                    input.current.focus();
                  }}
                  retry={
                    !live && i === rows.length - 1 ? () => send(row) : null
                  }
                />
              ))}
              {live && <Turn row={live} busy edit={() => {}} />}
            </div>
          )}
        </div>
        <div className={"wrap composer " + (empty ? "home" : "")}>
          {empty && (
            <div className="intro">
              <Logo size={60} />
              <h1>What shall we build?</h1>
            </div>
          )}
          {error && (
            <div role="alert">
              {error}
              <Btn title="Dismiss" onClick={() => setError("")}>
                <X />
              </Btn>
            </div>
          )}
          <div className="box">
            {file && (
              <div className="chip">
                {file.name}
                <Btn title="Remove attachment" onClick={() => setFile(null)}>
                  <X />
                </Btn>
              </div>
            )}
            <textarea
              ref={input}
              disabled={!!live}
              autoFocus
              aria-label="Message"
              placeholder="Ask anything, write code, or describe an image…"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              onKeyDown={(e) => {
                if (
                  e.key === "Enter" &&
                  !e.shiftKey &&
                  !e.nativeEvent.isComposing
                ) {
                  e.preventDefault();
                  send();
                }
              }}
            />
            <div className="flex items-center gap-1 relative">
              <input
                ref={picker}
                type="file"
                hidden
                onChange={(e) => {
                  attach(e.target.files[0]);
                  e.target.value = "";
                }}
              />
              <Btn
                disabled={!!live}
                title="Attach text, code or image"
                onClick={() => picker.current.click()}
              >
                <Paperclip />
              </Btn>
              <button className="tune" onClick={() => setMenu(!menu)}>
                <SlidersHorizontal />
                Settings
              </button>
              {menu && (
                <div className="settings">
                  <b>Generation settings</b>
                  {[
                    ["effort", "Reasoning", ["low", "medium", "high"]],
                    ["context", "Context tokens", [2048, 4096, 8192]],
                    ["size", "Image size (px)", [384, 512, 768, 1024]],
                  ].map(([key, label, values]) => (
                    <label key={key}>
                      {label}
                      <select
                        value={options[key]}
                        onChange={(e) =>
                          change(
                            key,
                            key === "effort" ? e.target.value : +e.target.value,
                          )
                        }
                      >
                        {values.map((v) => (
                          <option key={v}>{v}</option>
                        ))}
                      </select>
                    </label>
                  ))}
                </div>
              )}
              <span className="ml-auto muted text-xs">
                {live
                  ? elapsed + "s"
                  : ["flux", "zimage"].includes(options.model)
                    ? options.size + " × " + options.size
                    : ""}
              </span>
              <button
                className="send"
                disabled={!live && !prompt.trim()}
                aria-label={live ? "Stop" : "Send"}
                onClick={() => (live ? stop.current.abort() : send())}
              >
                {live ? <Square size={15} fill="currentColor" /> : <ArrowUp />}
              </button>
            </div>
          </div>
          {empty && (
            <div className="ideas">
              {ideas.map(([Icon, name, value]) => (
                <button
                  key={name}
                  onClick={() => {
                    setPrompt(value);
                    input.current.focus();
                    change(
                      "model",
                      name === "Create an image" ? "zimage" : "auto",
                    );
                  }}
                >
                  <Icon />
                  {name}
                  <ArrowUpRight />
                </button>
              ))}
            </div>
          )}
        </div>
        <footer>
          <ShieldCheck />
          Private by design · Chats stay on this Mac
        </footer>
      </main>
    </div>
  );
}
