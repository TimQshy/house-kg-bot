# lalafo-proxy — воркер-прокси на Cloudflare

lalafo.kg отвечает 403 на запросы с IP дата-центров, поэтому его половину
бота приходилось крутить на домашнем маке. Этот воркер — попытка убрать
такую зависимость: запрос уходит из сети Cloudflare, а не с раннера GitHub.

Схема: `бот -> https://lalafo-proxy.<твой-аккаунт>.workers.dev/... -> lalafo.kg`.
Путь и query передаются как есть, ответ возвращается без изменений.

## Развернуть

Нужен бесплатный аккаунт на dash.cloudflare.com и Node.js на маке.

```bash
cd worker
npx wrangler login          # откроет браузер, разрешить доступ
npx wrangler deploy         # напечатает адрес вида https://lalafo-proxy.<...>.workers.dev
```

Дальше — общий ключ, без него воркер стал бы открытым прокси
для всего интернета:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"   # придумать ключ
npx wrangler secret put PROXY_KEY                               # вставить его
```

## Подключить к боту

В `.env` (локально) и в **Settings → Secrets and variables → Actions**
(для GitHub) добавить две переменные:

```
LALAFO_PROXY_BASE=https://lalafo-proxy.<твой-аккаунт>.workers.dev
LALAFO_PROXY_KEY=<тот же ключ, что в wrangler secret>
```

Пусто = бот ходит на lalafo.kg напрямую, как раньше.

## Проверить, что работает

```bash
curl -s -o /dev/null -w "%{http_code}\n" \
  -H "x-proxy-key: <ключ>" \
  -H "country-id: 12" -H "language: ru_RU" \
  "https://lalafo-proxy.<твой-аккаунт>.workers.dev/api/search/v3/feed/search?category_id=2046&per-page=1&page=1"
```

`200` — прокси проходит. `403` — Cloudflare узнаёт своих же воркеров
и режет; тогда вариант не сработал, переходим к резидентному прокси.

## Что смотреть, если сломалось

```bash
npx wrangler tail           # живой лог запросов к воркеру
```

- `403 forbidden` от самого воркера — не совпал `x-proxy-key`.
- `500 PROXY_KEY not configured` — забыт `wrangler secret put`.
- `502 upstream fetch failed` — не достучались до lalafo.kg.
