/**
 * Прокси к lalafo.kg на Cloudflare Workers.
 *
 * Зачем: lalafo отдаёт 403 запросам с IP дата-центров (GitHub Actions
 * живёт в диапазонах Azure). Запрос из сети Cloudflare выглядит иначе,
 * и часто проходит там, где прямой запрос с раннера — нет.
 *
 * Что делает: /любой/путь?query -> https://lalafo.kg/любой/путь?query,
 * ответ отдаёт как есть. Доступ закрыт общим ключом PROXY_KEY, иначе
 * получился бы открытый прокси для всего интернета.
 */

const UPSTREAM = "https://lalafo.kg";

// Заголовки, которые нельзя пересылать наверх: часть выдаёт нас
// (cf-*, x-forwarded-*), часть переписывает сам fetch (host).
const DROP_REQUEST_HEADERS = [
  "host",
  "x-proxy-key",
  "cf-connecting-ip",
  "cf-ipcountry",
  "cf-ray",
  "cf-visitor",
  "cf-worker",
  "x-forwarded-for",
  "x-forwarded-proto",
  "x-real-ip",
  // Сжатием занимается сам runtime: fetch() распаковывает ответ,
  // а мы отдаём его уже распакованным. Пропустив заголовок клиента,
  // получили бы ответ с content-encoding: gzip и телом без gzip.
  "accept-encoding",
];

export default {
  async fetch(request, env) {
    if (!env.PROXY_KEY) {
      return new Response("PROXY_KEY not configured\n", { status: 500 });
    }
    if (request.headers.get("x-proxy-key") !== env.PROXY_KEY) {
      return new Response("forbidden\n", { status: 403 });
    }

    const incoming = new URL(request.url);
    const target = new URL(incoming.pathname + incoming.search, UPSTREAM);

    const headers = new Headers(request.headers);
    for (const name of DROP_REQUEST_HEADERS) headers.delete(name);
    // Бот шлёт origin/referer уже с lalafo.kg, но подстрахуемся:
    // с адресом воркера в этих полях запрос выглядит подозрительно.
    headers.set("origin", UPSTREAM);
    if (!headers.get("referer")) headers.set("referer", UPSTREAM + "/");

    let upstream;
    try {
      upstream = await fetch(target.toString(), {
        method: request.method,
        headers,
        body: request.method === "GET" || request.method === "HEAD"
          ? undefined
          : request.body,
        redirect: "follow",
      });
    } catch (e) {
      return new Response(`upstream fetch failed: ${e}\n`, { status: 502 });
    }

    // Set-Cookie приходит с Domain=lalafo.kg — для клиента, который
    // ходит на *.workers.dev, такая кука чужая, и он её выбросит.
    // Срезаем Domain, чтобы кука прилипла к адресу воркера и
    // прогрев сессии имел смысл.
    const out = new Headers(upstream.headers);
    // См. про accept-encoding выше: тело уже распаковано, длина другая.
    out.delete("content-encoding");
    out.delete("content-length");
    out.delete("set-cookie");
    for (const cookie of upstream.headers.getSetCookie()) {
      out.append(
        "set-cookie",
        cookie.split(";").filter((p) => !/^\s*domain=/i.test(p)).join(";"),
      );
    }

    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: out,
    });
  },
};
