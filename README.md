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
| CVE-2024-23222 | ❌ | Coruna exploit нужен WebAssembly |
| **CVE-2026-43720** | **✅ РАБОТАЕТ** | Canvas getContext() re-entrant UAF |
| CVE-2023-42916 | 🔍 Исследуем | WebKit OOB read (Safari 17.0 уязвим, bug 265041) |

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

## Info leak — текущие исследования (Stage 8)

Canvas UAF даёт same-type alias, но НЕ ликает heap pointers. Нужен отдельный info leak.

**Тестируем:**
1. **FontFaceSet::load() UAF** — freed CSSFontFace (192B) reclaim через ArrayBuffer. На 14.10 ликает heap pointers at +0x58/+0x68. Не нужен JIT/SAB/Wasm.
2. **APNG overread** — malformed APNG frame может читать uninitialized heap. На 14.10 работало, на 14.20 заблокировано.
3. **CVE-2023-42916** — WebKit OOB read (bug 265041). PS5 Safari 17.0 уязвим (fix в 17.1.2). Нет публичного PoC.

**Не сработало (stages 1-7b):**
- float64 property scan, drawImage UAF canvas, toDataURL, save/restore, Pattern GC UAF
- Resizable AB + putImageData, font string probing, transferFromImageBitmap
- AB spray в freed lineDash Vector, cross-type confusion через AB spray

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
