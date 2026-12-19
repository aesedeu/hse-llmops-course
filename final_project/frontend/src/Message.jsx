import React, { useEffect, useState } from "react";
import Markdown from "react-markdown";
import gfm from "remark-gfm";
import { Check, Copy, FileText, RotateCcw, Search } from "lucide-react";

export function Mark({ size = 30 }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      aria-hidden="true"
    >
      {[0, 45, 90, 135].map((a, i) => (
        <ellipse
          key={a}
          cx="20"
          cy="20"
          rx="7.5"
          ry="18"
          transform={"rotate(" + a + " 20 20)"}
          stroke={["#9e94ff", "#b8a5ff", "#bcb7ff", "#8d80ef"][i]}
          strokeWidth="2.25"
        />
      ))}
    </svg>
  );
}
function CopyButton({ value }) {
  const [ok, set] = useState(false);
  return (
    <button
      title="Скопировать"
      onClick={async () => {
        await navigator.clipboard.writeText(value);
        set(true);
        setTimeout(() => set(false), 1500);
      }}
    >
      {ok ? <Check /> : <Copy />}
    </button>
  );
}
function Code({ children, className }) {
  const lang = className?.slice(9);
  const [html, set] = useState("");
  useEffect(() => {
    let alive = true;
    if (lang)
      import("shiki")
        .then((m) =>
          m.codeToHtml(String(children), { lang, theme: "github-dark" }),
        )
        .then((x) => alive && set(x))
        .catch(() => {});
    return () => {
      alive = false;
    };
  }, [children, lang]);
  if (!lang && !String(children).endsWith("\n")) return <code>{children}</code>;
  return (
    <div className="code">
      <div className="flex items-center justify-between px-3">
        {lang || "text"} <CopyButton value={children} />
      </div>
      {html ? (
        <div dangerouslySetInnerHTML={{ __html: html }} />
      ) : (
        <pre>{children}</pre>
      )}
    </div>
  );
}
const components = { code: Code, pre: ({ children }) => <>{children}</> };
export function Message({ m, retry }) {
  if (m.role === "user") return <div className="bubble">{m.content}</div>;
  return (
    <article>
      <div className="flex gap-2 items-center font-semibold mb-3">
        <Mark size={24} />
        Folio
      </div>
      {m.reasoning && (
        <details>
          <summary>Рассуждения</summary>
          {m.reasoning}
        </details>
      )}
      {(m.tool || m.hits != null) && (
        <small className="flex items-center gap-2">
          <Search />
          {m.tool || "Найдено фрагментов: " + m.hits}
        </small>
      )}
      <div className="markdown">
        <Markdown remarkPlugins={[gfm]} components={components}>
          {m.content}
        </Markdown>
      </div>
      {m.status === "streaming" && !m.content && (
        <span className="animate-pulse">•••</span>
      )}
      {m.sources?.length > 0 && (
        <div className="flex gap-2 flex-wrap my-3">
          {m.sources.map((s, i) => (
            <a
              key={i}
              className="source"
              target="_blank"
              rel="noreferrer"
              href={"/api/documents/" + s.document_id + "/file#page=" + s.page}
            >
              <FileText />[{s.num ?? i + 1}] {s.filename} · стр. {s.page}
            </a>
          ))}
        </div>
      )}
      <div className="flex items-center gap-1 muted">
        {m.status === "failed"
          ? "Ошибка генерации"
          : m.status === "cancelled"
            ? "Остановлено"
            : ""}
        {m.content && <CopyButton value={m.content} />}
        {retry && (
          <button title="Повторить ответ" onClick={retry}>
            <RotateCcw />
          </button>
        )}
        {m.usage?.total_tokens > 0 && (
          <small>{m.usage.total_tokens} ток.</small>
        )}
      </div>
    </article>
  );
}
