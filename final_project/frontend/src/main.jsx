import React, { useEffect, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  Plus,
  PanelLeft,
  Search,
  MessageSquare,
  Sun,
  Moon,
  ArrowUp,
  Paperclip,
  FileText,
  Square,
  Trash2,
  Pencil,
  X,
  ArrowUpRight,
  BookOpen,
  Layers,
  ScanText,
  Check,
  ChevronDown,
  Files,
} from "lucide-react";
import { api, stream } from "./api";
import { Mark, Message } from "./Message";
import "./style.css";

const suggestions = [
  [
    ScanText,
    "Сделать выжимку",
    "Кратко перескажи документ и выдели главные тезисы.",
  ],
  [
    Layers,
    "Сравнить файлы",
    "Сравни документы и покажи ключевые отличия в таблице.",
  ],
  [BookOpen, "Объяснить тему", "Объясни простыми словами: "],
];
const status = {
  uploaded: "В очереди",
  processing: "Чтение",
  embedding: "Индексация",
  failed: "Ошибка",
  ready: "Готово",
};
function App() {
  const [light, theme] = useState(localStorage.theme === "light");
  const [side, toggle] = useState(innerWidth > 760);
  const [q, filter] = useState("");
  const [id, select] = useState("");
  const [list, chats] = useState([]);
  const [docs, files] = useState([]);
  const [items, messages] = useState([]);
  const [text, write] = useState("");
  const [error, warn] = useState("");
  const [busy, working] = useState(false);
  const [uploading, upload] = useState(false);
  const [drag, dragging] = useState(false);
  const [health, info] = useState({});
  const [panel, show] = useState(false);
  const file = useRef(),
    box = useRef(),
    scroll = useRef(),
    run = useRef(),
    active = useRef(""),
    stick = useRef(true);
  const fail = (e) => warn(e.message);
  const refresh = () => api("/chats").then(chats).catch(fail);
  const updateDocs = (cid) =>
    api("/chats/" + cid + "/documents")
      .then((d) => {
        if (active.current === cid) files(d);
      })
      .catch(fail);
  useEffect(() => {
    refresh();
    const check = () =>
      api("/health")
        .then(info)
        .catch(() => info({}));
    check();
    const t = setInterval(check, 12000);
    return () => clearInterval(t);
  }, []);
  const indexing = docs.some((d) => !["failed", "ready"].includes(d.status));
  useEffect(() => {
    if (indexing) {
      const t = setInterval(() => updateDocs(id), 1500);
      return () => clearInterval(t);
    }
  }, [id, indexing]);
  useEffect(() => {
    if (scroll.current && stick.current)
      scroll.current.scrollTop = scroll.current.scrollHeight;
  }, [items]);
  useEffect(() => {
    box.current.style.height = "auto";
    box.current.style.height = Math.min(170, box.current.scrollHeight) + "px";
  }, [text]);
  const locked = busy || uploading;
  async function open(cid) {
    if (locked) return;
    active.current = cid;
    select(cid);
    messages([]);
    files([]);
    warn("");
    write("");
    stick.current = true;
    if (innerWidth <= 760) toggle(false);
    if (cid) {
      updateDocs(cid);
      try {
        const rows = await api("/chats/" + cid + "/messages");
        if (active.current === cid) messages(rows);
      } catch (e) {
        fail(e);
      }
    }
    box.current.focus();
  }
  async function ensure() {
    if (active.current) return active.current;
    const c = await api("/chats", "POST");
    active.current = c.id;
    select(c.id);
    refresh();
    return c.id;
  }
  async function add(input) {
    if (locked || !input.length) return;
    upload(true);
    warn("");
    try {
      const cid = await ensure();
      for (const f of input) {
        try {
          if (
            !f.name.toLowerCase().endsWith(".pdf") ||
            f.size > 50 * 1024 * 1024
          )
            throw Error("Выберите PDF до 50 МБ");
          const data = new FormData();
          data.append("file", f);
          await api("/chats/" + cid + "/documents", "POST", data);
        } catch (e) {
          fail(e);
        }
        await updateDocs(cid);
      }
    } catch (e) {
      fail(e);
    } finally {
      upload(false);
    }
  }
  async function send(content = text.trim(), retry = false) {
    if (!content || locked || indexing) return;
    if (!health.configured) {
      warn(
        "Укажите LITELLM_API_KEY и LITELLM_MODEL в .env и перезапустите backend.",
      );
      return;
    }
    working(true);
    warn("");
    stick.current = true;
    const ctrl = new AbortController();
    run.current = ctrl;
    let started = false;
    try {
      const cid = await ensure();
      let m = { role: "assistant", content: "", status: "streaming" };
      await stream(cid, content, retry, ctrl.signal, (event, data) => {
        if (event === "run_started") {
          started = true;
          ctrl.mid = data;
          write("");
          messages([
            ...(retry
              ? items.slice(0, -1)
              : [...items, { role: "user", content }]),
            m,
          ]);
          refresh();
          return;
        }
        if (event === "error") warn(data);
        if (event === "reasoning_delta")
          m = { ...m, reasoning: (m.reasoning || "") + data };
        if (event === "content_delta") m = { ...m, content: m.content + data };
        if (event === "tool_started") m = { ...m, tool: "Поиск · " + data };
        if (event === "tool_finished")
          m = { ...m, tool: null, hits: (m.hits || 0) + data };
        if (event === "usage" || event === "sources")
          m = { ...m, [event]: data };
        if (event === "done") m = { ...m, status: data };
        const snapshot = m;
        messages((prev) => [...prev.slice(0, -1), snapshot]);
      });
    } catch (e) {
      if (e.name !== "AbortError") fail(e);
      if (started)
        messages((prev) =>
          prev.map((m) =>
            m.status === "streaming" ? { ...m, status: "cancelled" } : m,
          ),
        );
    } finally {
      working(false);
      run.current = null;
      refresh();
    }
  }
  function stop() {
    const r = run.current;
    if (r?.mid)
      api("/runs/" + r.mid + "/cancel", "POST").catch(() => r.abort());
    else r?.abort();
  }
  async function edit(c, del) {
    try {
      if (del) {
        if (!confirm("Удалить чат и все его документы?")) return;
        await api("/chats/" + c.id, "DELETE");
        if (id === c.id) open("");
      } else {
        const title = prompt("Название диалога", c.title)?.trim();
        if (title) await api("/chats/" + c.id, "PATCH", { title });
      }
      refresh();
    } catch (e) {
      fail(e);
    }
  }
  const filtered = list.filter((c) =>
    c.title.toLowerCase().includes(q.toLowerCase()),
  );
  const empty = !items.length;
  return (
    <div className={"shell " + (light ? "light" : "")}>
      {side && (
        <>
          <div className="shade" onClick={() => toggle(false)} />
          <aside>
            <div className="flex items-center justify-between mb-7 px-1">
              <div className="brand">
                <Mark size={32} />
                Folio
              </div>
              <button title="Скрыть панель" onClick={() => toggle(false)}>
                <PanelLeft />
              </button>
            </div>
            <button className="new" disabled={locked} onClick={() => open("")}>
              <Plus />
              Новый чат
            </button>
            <label className="search">
              <Search />
              <input
                placeholder="Поиск чатов"
                value={q}
                onChange={(e) => filter(e.target.value)}
              />
            </label>
            <h3>История</h3>
            <div className="flex-1 overflow-y-auto">
              {filtered.map((c) => (
                <div
                  key={c.id}
                  className={"chat group " + (id === c.id ? "selected" : "")}
                >
                  <button
                    className="flex-1 min-w-0"
                    disabled={locked}
                    onClick={() => open(c.id)}
                  >
                    <MessageSquare />
                    <span className="truncate">{c.title}</span>
                  </button>
                  <div className="hidden group-hover:flex group-focus-within:flex">
                    <button
                      title="Переименовать"
                      disabled={locked}
                      onClick={() => edit(c, false)}
                    >
                      <Pencil />
                    </button>
                    <button
                      title="Удалить чат"
                      disabled={locked}
                      onClick={() => edit(c, true)}
                    >
                      <Trash2 />
                    </button>
                  </div>
                </div>
              ))}
              {!filtered.length && (
                <p className="muted text-sm px-3">
                  {q ? "Чаты не найдены" : "Здесь появятся ваши чаты"}
                </p>
              )}
            </div>
            <button
              className="theme"
              onClick={() => {
                localStorage.theme = light ? "dark" : "light";
                theme(!light);
              }}
            >
              {light ? <Moon /> : <Sun />}
              {light ? "Тёмная тема" : "Светлая тема"}
            </button>
          </aside>
        </>
      )}
      <main
        onDragOver={(e) => {
          e.preventDefault();
          dragging(true);
        }}
        onDrop={(e) => {
          e.preventDefault();
          dragging(false);
          add([...e.dataTransfer.files]);
        }}
      >
        {drag && (
          <div className="drop" onDragLeave={() => dragging(false)}>
            Отпустите PDF здесь
          </div>
        )}
        <header>
          {!side && (
            <button title="Показать панель" onClick={() => toggle(true)}>
              <PanelLeft />
            </button>
          )}
          <button className="model" onClick={() => show(!panel)}>
            <i className={health.configured ? "green" : ""} />
            <span className="truncate">{health.model || "LiteLLM"}</span>
            <ChevronDown />
          </button>
          {panel && (
            <div className="panel" onClick={() => show(false)}>
              {health.configured
                ? "Модель из настроек backend"
                : "Требуется настройка .env"}
              <br />
              {health.model || "LITELLM_MODEL и LITELLM_API_KEY"}
            </div>
          )}
          <button
            className="ml-auto"
            onClick={() => file.current.click()}
            disabled={locked}
          >
            <Files />
            Документы <b>{docs.length}</b>
          </button>
        </header>
        <section
          ref={scroll}
          onScroll={(e) => {
            const el = e.currentTarget;
            stick.current =
              el.scrollHeight - el.scrollTop - el.clientHeight < 100;
          }}
        >
          {empty ? (
            <div className="welcome">
              <div className="hero">
                <Mark size={72} />
              </div>
              <h1>С чего начнём?</h1>
              <p>Задайте вопрос или добавьте PDF для анализа</p>
              <div className="cards">
                {suggestions.map(([Icon, title, value], i) => (
                  <button
                    key={title}
                    onClick={() => {
                      write(value);
                      box.current.focus();
                    }}
                  >
                    <span>
                      <Icon />
                      <ArrowUpRight />
                    </span>
                    {title}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="thread">
              {items.map((m, i) => (
                <Message
                  m={m}
                  key={i}
                  retry={
                    !locked && i === items.length - 1 && i > 0
                      ? () => send(items[i - 1].content, true)
                      : null
                  }
                />
              ))}
            </div>
          )}
        </section>
        <footer>
          {error && (
            <div className="alert">
              {error}
              <button onClick={() => warn("")}>
                <X />
              </button>
            </div>
          )}
          <div className="composer">
            <input
              hidden
              ref={file}
              type="file"
              accept="application/pdf"
              multiple
              onChange={(e) => {
                add([...e.target.files]);
                e.target.value = "";
              }}
            />
            <div className="flex flex-wrap gap-2 max-h-36 overflow-auto">
              {docs.map((d) => (
                <div className="doc" key={d.id}>
                  <FileText />
                  <a
                    target="_blank"
                    rel="noreferrer"
                    href={"/api/documents/" + d.id + "/file"}
                  >
                    <strong>{d.filename}</strong>
                    <small>
                      {status[d.status]}{" "}
                      {d.status === "embedding" && d.progress + "%"} {d.note}
                    </small>
                  </a>
                  {d.status === "ready" && <Check color="#56ba99" />}
                  <button
                    title="Удалить PDF"
                    disabled={locked}
                    onClick={async () => {
                      if (confirm("Удалить PDF и его индекс?"))
                        try {
                          await api("/documents/" + d.id, "DELETE");
                          await updateDocs(id);
                          messages(await api("/chats/" + id + "/messages"));
                        } catch (e) {
                          fail(e);
                        }
                    }}
                  >
                    <X />
                  </button>
                </div>
              ))}
            </div>
            <textarea
              rows={1}
              maxLength={40000}
              ref={box}
              placeholder="Напишите сообщение…"
              value={text}
              onChange={(e) => write(e.target.value)}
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
            <div className="flex items-center">
              <button
                className="attach"
                disabled={locked}
                onClick={() => file.current.click()}
              >
                <Paperclip />
                {uploading ? "Загрузка…" : "Добавить PDF"}
              </button>
              {indexing && <small>Индексация…</small>}
              {busy ? (
                <button className="send" title="Остановить" onClick={stop}>
                  <Square fill="currentColor" />
                </button>
              ) : (
                <button
                  className="send"
                  title="Отправить"
                  disabled={!text.trim() || uploading || indexing}
                  onClick={() => send()}
                >
                  <ArrowUp />
                </button>
              )}
            </div>
          </div>
          <div className="hint">
            Folio может ошибаться. Проверяйте важную информацию.
          </div>
        </footer>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")).render(<App />);
