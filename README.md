# ps5-unix

Проект по запуску Linux на PlayStation 5 (FW 14.23).

## Статус

🟢 **Canvas UAF (CVE-2026-43720) подтверждён на FW 14.23!** Type confusion через heap spray работает. Строим arbitrary read/write.

## Наша PS5

- **FW:** 14.23 (`26.07-14.23.00.00-00.00.00.0.1`)
- **Браузер:** WebKit 605.1.15 / Safari 17.0
- **Архитектура:** x86-64 (AMD Zen 2), little-endian, нет PAC
- **IP:** `10.42.0.188` (изолированная LAN, без интернета)

## Что Sony отключила в браузере

- ❌ WebAssembly
- ❌ SharedArrayBuffer
- ❌ WebGL / WebGL2
- ❌ ServiceWorker, indexedDB
- ❌ OffscreenCanvas, crypto.subtle
- ❌ **JIT (DFG/FTL) — ОТКЛЮЧЁН** (подтверждено timing-тестом: speedup 0.99x)

## Что доступно

- ✅ Canvas 2D + bitmaprenderer
- ✅ Resizable ArrayBuffer (`new ArrayBuffer(n, {maxByteLength: m})`)
- ✅ FontFace / FontFaceSet
- ✅ structuredClone, Atomics
- ✅ fetch, WebSocket, Worker, SharedWorker
- ✅ ArrayBuffer, DataView, TypedArrays, BigInt
- ✅ Proxy, Reflect, WeakRef, FinalizationRegistry
- ✅ MutationObserver, IntersectionObserver, ResizeObserver

## Среда PS5 (по данным исследований)

- IsoHeap: **отключён** (упрощает reclaim)
- Gigacage: **отключён**
- PAC: **нет** (x86-64)
- JIT RWX pages: **нет** (JIT отключён)
- ASLR: **включён** (нужен info leak)

## Испробованные CVE

| CVE | Статус | Причина |
|-----|--------|---------|
| CVE-2023-41993 | ❌ | Нужен DFG JIT, который отключён |
| CVE-2024-44308 | ❌ | Нужен DFG JIT + SharedArrayBuffer |
| CVE-2024-23222 | ❌ | DFG JIT TOCTOU — JIT отключён |
| CVE-2024-1580 | ❌ | dav1d AV1 decoder, не WebKit |
| **CVE-2026-43720** | **✅ РАБОТАЕТ** | Canvas getContext() re-entrant UAF |
| CVE-2023-42852 | ❌ | YARR regex OOB — /v flag работает, regex не крашит (пропатчен) |
| CVE-2023-42916 | 🔍 Нет PoC | WebKit OOB read (bug 265041, fix в 17.1.2) |
| CVE-2023-41976 | 🔍 Нет PoC | UAF, ACE (Safari 17.1) |
| CVE-2023-40447 | 🔍 Нет PoC | Memory handling ACE (Safari 17.1) |
| CVE-2024-23213 | 🔍 Нет PoC | Memory handling ACE (Safari 17.3) |

## Прогресс эксплойта (CVE-2026-43720)

- [x] Fingerprint PS5 браузера (WebKit 605.1.15 / Safari 17.0)
- [x] Диагностика: JIT отключён, Resizable ArrayBuffer есть
- [x] UAF trigger: re-entrant getter в getContext('bitmaprenderer', options)
- [x] Heap reclaim: spray 32 Canvas2D 64x64 → dangling context overlay
- [x] Type confusion: lineWidth 1337→43, globalAlpha 0.1337→0.5
- [x] Операции через dangling: fillRect, getImageData работают без краша
- [x] Определить точный spray index (aliased canvas)
- [x] Bidirectional read/write всех полей State (float32/float64/string/transform)
- [ ] **Info leak: вытащить heap pointer для ASLR bypass**
- [ ] **Forge lineDash Vector для arbitrary read/write**
- [ ] Sandbox escape (FreeBSD jail)
- [ ] Kernel read/write
- [ ] Загрузка Linux

## Info leak — текущие исследования (Stage 10)

Canvas UAF даёт same-type alias, но НЕ ликает heap pointers. Нужен отдельный info leak.

**Не протестированные CVE (нет публичных PoC):**
- CVE-2023-42916 (OOB read), CVE-2023-41976 (UAF), CVE-2023-40447 (mem), CVE-2024-23213 (mem)
- Все баги security-restricted на WebKit Bugzilla

**Stage 11 — активные направления:**
- Intl/ICU attack surface (Intl.Segmenter, ListFormat, NumberFormat — ICU OOB history)
- MediaSource + createImageBitmap (crop OOB, chained bitmap UAF, OffscreenCanvas transfer)
- Opus 5.5 query (docs/opus-query-stage11-v2.md) — ждёт ответа

**Уже проверено (Stage 11, нет крашей):**
- SVG/SMIL DOM lifecycle — все манипуляции стабильны
- CSSFontFace iterateClients UAF (CVE-2026-43715) — объекты НЕ фрилятся на 14.23
- WebAudio/AudioContext — ОТКЛЮЧЁН

**Дополнительные доступные API (обнаружены Stage 11):**
- MediaSource, createImageBitmap, Path2D, Intl.Segmenter, Intl.ListFormat, adoptedStyleSheets

**Мёртвые направления (Stage 8-10) — всё протестировано на PS5 14.23:**
- Canvas UAF same-type alias — getters возвращают JS объекты, не raw pointers
- RAB valueOf resize races — bounds re-checked после valueOf (set/fill/copyWithin/DataView)
- RAB grow/shrink stale data — PS5 зануляет на каждый resize, rapid cycle race тоже нет
- ArrayBuffer.slice size confusion — oversized result, но extra bytes = zero (не stale heap)
- CVE-2023-42852 YARR regex OOB — /v flag работает, но regex не крашит (пропатчен)
- Cross-type spray — alias canvas alive = память не фрилится
- FontFaceSet UAF — объекты не фрилятся на 14.23
- APNG overread — декодер блокирует malformed frames на 14.20+
- RAB OOB — JSC канонизирует NaN, Uint32 возвращает 0
- RAB + Canvas UAF overlap — разные аллокаторы, краш
- content-visibility UAF — CSS property только с Safari 18.0
- CVE-2024-23222 — DFG JIT TOCTOU, JIT отключён

**Контекст:** ВСЕ исследователи PS5 14.20+ застряли на info leak. Это главный блокер.

## Как работает UAF

1. Создаём canvas, определяем getter на options.alpha
2. Вызываем `canvas.getContext('bitmaprenderer', options)`
3. Getter срабатывает до установки контекста → создаём 2d context
4. bitmaprenderer завершается → фрилит 2d context через unique_ptr
5. JS-ссылка на 2d context **жива**, но память **освобождена**
6. Spray Canvas2D → freed memory reclaimed spray-объектом
7. Операции через dangling reference попадают в spray-объект → type confusion

## Структура проекта

```
ps5-unix/
├── docs/                 — документация, fingerprint PS5
├── server/               — HTTP/HTTPS сервер для PS5
│   ├── www/              — страницы для PS5 браузера
│   │   ├── index.html    — главная с навигацией
│   │   ├── canvas-exploit.html — Canvas UAF эксплойт
│   │   ├── canvas-test.html    — тест Canvas UAF вектора
│   │   ├── diag.html     — JIT/features диагностика
│   │   ├── exploit.html  — CVE-2023-41993 (не работает)
│   │   ├── helper.js     — PS5 offsets + logging
│   │   ├── int64.js      — 64-bit integer class
│   │   └── util.js       — hex utils
│   ├── reports/          — JSON отчёты с PS5
│   └── captive2.py       — captive portal сервер
├── exploits/             — клонированные PoC
│   ├── Byepervisor/
│   ├── CVE-2023-41993/
│   ├── cve-2024-44308/
│   ├── PS5-IPV6-Kernel-Exploit/
│   └── ps5-payload-elfldr/
├── secrets/              — пароли (не коммитить!)
└── README.md
```

## Инфраструктура

- **DNS:** dnsmasq `address=/#/10.42.0.1` — все домены → наш сервер
- **Сервер:** captive2.py на портах 80/443/8081 (HTTP + HTTPS)
- **Браузер PS5:** Настройки → Руководство пользователя
- **Логи:** все запросы PS5 + POST /log из эксплойтов (синхронный XHR)
- **Сеть:** PS5 изолирована на 10.42.0.0/24, без интернета

## Безопасность

- **WebKit эксплойт (текущий этап):** риск кирпича **НУЛЕВОЙ**. Максимум — краш браузера
- **Kernel R/W:** риск низкий, ребут через кнопку питания
- **SPI flash запись:** риск **ВЫСОКИЙ** — перед любой записью делаем полный бэкап flash
- **Правило: ВСЕГДА бэкап перед записью на любой уровень ниже userland**

## Требования к памяти PS5

PS5 браузер ограничен по памяти. Перед запуском эксплойтов:
- **Закрыть все игры/приложения** (Sims 4 и т.д.)
- Spray максимум **50 canvas 64x64** (не 200 и не 300x300)
- Повторные UAF (info leak loop) крашат рендерер — не использовать

## Железо

- **PS5:** FW 14.23, подключена по LAN к ноутбуку
- **Ноутбук:** ASUS Vivobook M6500QC, Ryzen 5 5600H, RTX 3050
- **SPI-программатор:** есть (резервный путь)

## Проблемы и решения

| Проблема | Решение |
|----------|---------|
| PS5 не открывает captive portal | Настройки → Руководство пользователя |
| dnsmasq config broken (пароль в файле) | Перезаписали чистой директивой |
| JIT-CVE не триггерятся | JIT отключён на 14.23 — переключились на DOM UAF |
| Не хватает памяти (200 canvas 300x300) | Уменьшили до 32 canvas 64x64 |
| "Недостаточно памяти системы" (RAM) | Фоновые сервисы PS5 (трофеи, обновления) получали 302 на exploit-страницу — грузили её десятки раз. Fix: 302 только для captive portal хостов, остальное 404 |
