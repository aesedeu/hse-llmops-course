export async function api(path, method = "GET", body, signal) {
  const form = body instanceof FormData;
  const r = await fetch("/api" + path, {
    method,
    signal,
    headers: form ? {} : { "Content-Type": "application/json" },
    body: form ? body : JSON.stringify(body),
  });
  if (!r.ok) {
    const detail = (await r.json().catch(() => ({}))).detail;
    throw Error(
      typeof detail === "string" ? detail : "Ошибка запроса · " + r.status,
    );
  }
  return path.endsWith("/stream") ? r.body : r.json();
}
export async function stream(id, content, retry, signal, receive) {
  const body = await api(
    "/chats/" + id + "/stream",
    "POST",
    { content, retry },
    signal,
  );
  const reader = body.pipeThrough(new TextDecoderStream()).getReader();
  let pending = "",
    done = false;
  while (true) {
    const part = await reader.read();
    if (part.done) break;
    const frames = (pending + part.value).split("\n\n");
    pending = frames.pop();
    for (const frame of frames) {
      if (!frame.startsWith("event: ")) continue;
      const [event, data] = frame.split("\n");
      const key = event.slice(7);
      receive(key, JSON.parse(data.slice(6)));
      if (key === "done") done = true;
    }
  }
  if (!done) throw Error("Соединение прервано");
}
