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
| CVE-2023-42916 | ❌ | B3 JIT ExtractRegister overflow — ТРЕБУЕТ JIT |
| CVE-2023-42917 | ❌ | flattenDictionaryStructure race — ТРЕБУЕТ JIT threads |
| CVE-2023-41976 | ❌ | ScrollbarsControllerMac.mm UAF — macOS only |
| CVE-2023-40447 | ❌ | AudioSessionRoutingArbitratorProxyCocoa UAF — Cocoa only |
| CVE-2024-23213 | 🔍 Тест | EME requestMediaKeySystemAccess UAF — нужно проверить EME на PS5 |
| CVE-2023-42950 | 🔍 Тест | URLParser stale pointer (WTF, кросс-платформ, крашит) |
| **Bug 262616** | **🔍 ТЕСТ** | **structuredClone index/NonIndexPropertiesTag confusion** |
| Bug 263794 | 🔍 Тест | RAB resize + ArrayBufferView fail в structuredClone |
| Bug 265975 | 🔍 Тест | CloneSerializer/Deserializer objectPool mismatch |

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

## Info leak — текущие исследования

Canvas UAF даёт same-type alias, но НЕ ликает heap pointers. Нужен отдельный info leak.

### CVE deep research (Stage 19 CVE analysis)

Проанализированы актуальные коммиты-фиксы через diff WebKitGTK тегов 2.42.1-2.42.5:

**МЁРТВЫЕ (требуют JIT или platform-specific):**
- CVE-2023-42916: B3 JIT `ExtractRegister` overflow (`lowWidth == datasize`), файл `B3LowerToAir.cpp`
- CVE-2023-42917: `flattenDictionaryStructure` race между JIT compiler threads, `Structure.cpp`
- CVE-2023-40447: `AudioSessionRoutingArbitratorProxyCocoa.mm` — Cocoa-only
- CVE-2023-41976: `ScrollbarsControllerMac.mm` — Mac-only
- IndexedDB UAF (bug 264180): indexedDB отключён на PS5

**ЖИВЫЕ (кросс-платформенные, тестируем):**
- **Bug 262616**: `structuredClone` index `0xFFFFFFFD` совпадает с `NonIndexPropertiesTag` — type confusion в десериализаторе
- **Bug 263794**: RAB resize во время `structuredClone` создаёт failed ArrayBufferView
- **Bug 265975**: `objectPool` mismatch в CloneSerializer/Deserializer
- **CVE-2024-23213**: EME `requestMediaKeySystemAccess` raw Document* UAF
- **CVE-2023-42950**: URLParser stale pointer после buffer reallocation

### Stage 19 — FontFace.prototype.then UAF (текущий)

Техника ZigZagBoi1 (подтверждена на 14.00/14.10, тестируем на 14.23):
- **FontFace.prototype.then** getter перехватывает thenable check во время `document.fonts.load()`
- Внутри getter: удаление style element + force layout = free CSSFontFace (192 байта)
- ArrayBuffer spray рекламирует freed память
- Engine continuation пишет heap pointers на +0x58/+0x68 через ~60ms
- ZigZagBoi1: `+0x58` = WeakHashSet impl, `+0x68` = WeakPtr impl (heap addresses)
- **Одна попытка на WebProcess** (вторая зависает)
- Наш stage8 использовал другой trigger (после load, не во время) — поэтому "не фрилится на 14.23" может быть false negative

Probe A: .then getter + style removal (основной ZigZagBoi1 подход)
Probe B: .then getter + JS+CSS combined load
Probe C: .loaded promise + re-entrant destruction
Probe D: Symbol.toPrimitive on FontFace during load
Probe E: fonts.ready + immediate destruction

### Stage 24 — Cross-Type Spray (bmalloc size class isolation, dead)

**S24 Direct AB spray (crashed):**
- ArrayBuffer backing stores в ДРУГОМ bmalloc size class, чем Canvas2D context
- Прямой AB spray без same-type spray = instant SEGFAULT

**S24B Cross-Type Relay (confirmed GC relay, AB mismatch):**
- **Test A (Relay):** Same-type spray HIT idx=9. Marker 77777.77777 confirmed. After GC: lw=1 (spray ctx FREED!). After AB spray: still 1 — AB не рекламирует
- **Test B:** 380 ABs across 19 sizes без same-type = crash
- **Test C:** Warmup 30 + free + GC + UAF + 520 ABs = crash

**Вывод:** GC relay РАБОТАЕТ (spray context IS freed), но AB backing stores в другом bmalloc size class. ISO_ALLOCATED на CanvasRenderingContext2D = cross-type spray с ANY другим типом невозможен.

### Stage 23 — Editing Re-entrancy + CVE TOCTOU (all dead)

**S23 execCommand + MutationObserver re-entrancy (6 tests, all passed):**
- **A:** insertHTML + MO — MO НЕ срабатывает во время execCommand (mutCount=0)
- **B:** delete + beforeinput — beforeinput fires! Re-entrant execCommand("bold") РАБОТАЕТ. Но краша нет
- **C:** formatBlock + MO — MO не сработал
- **D:** undo + Selection — undo OK
- **E:** insertHTML nested + shadow DOM — всё стабильно
- **F:** paste + Range — 10x insert+undo cycle OK

**S23B Uint32Array OOB + CVE-2023-38600 copyWithin:**
- **Test D:** Canvas UAF state read — все поля читаются (spray hit), hex dump OK
- **Test F:** CVE-2023-38600 copyWithin TOCTOU — **ПРОПАТЧЕН** на 14.23. copyWithin completed OK

**S23C Crash isolation (8 step tests):**
- Все операции работают при spray hit
- Краши ТОЛЬКО от spray miss (нондетерминистическая heap alignment)
- getImageData, strings, lineDash, transform — всё стабильно
- **НИ ОДИН field не содержит heap pointers** — только logical state values

### Stage 22 — RAB TypedArray Sort TOCTOU (подтверждён, не exploitable)

**JSC sort() НЕ перепроверяет длину TypedArray после RAB resize в comparator callback.**

Подтверждённый баг:
- Float64Array/Int32Array/Uint32Array.sort() захватывает length до comparator
- Comparator вызывает `rab.resize(small)` — sort продолжает с old length
- OOB read/write в пределах *той же* физической аллокации RAB

Результаты S22 (6 тестов A-F):
- **A: Float64Array sort + shrink** — sort продолжает OOB, но значения = stale data из исходного fill
- **B: set + Proxy + shrink** — `ta.set(proxySrc)` выбрасывает TypeError при OOB
- **C: Int32Array sort + shrink** — 372 вызова comparator, OOB значения = stale (оригинальные `ia.length-i`)
- **D: valueOf TOCTOU** — `u8.set(evil)` shrink в valueOf, `set` кидает TypeError
- **E: Array.from + RAB** — `Array.from(f64, fn)` возвращает undefined после shrink
- **F: slice + Symbol.species** — species getter срабатывает, но slice возвращает нули

Результаты S22B (6 тестов A-F):
- **A: sort OOB write + grow** — nonzero=2/25 после grow. **grow() ОБНУЛЯЕТ!**
- **B: 3 цикла sort+grow** — все 0/23 past boundary. grow() всегда зануляет
- **C: Uint32Array sort OOB** — ua[2..99]=ALL ZERO после grow
- **D: sort + allocation spray** — unexpected=0/23. Spray не попадает в RAB allocation
- **E: Range + DOM removal** — Range корректно отслеживает удаление нод
- **F: Custom elements lifecycle** — 4 connected + 4 disconnected, re-entrant safe

**Вывод: баг РЕАЛЬНЫЙ, но НЕ exploitable для info leak:**
1. RAB не освобождает физ. память при shrink (stale data из собственной аллокации)
2. grow() зануляет новые байты (OOB-записи НЕ переживают grow)
3. OOB значения = оригинальные fill данные, не heap pointers

### Stage 21 — CVE-2024-40782 Ruby Layout UAF (backported, dead)

Тесты A-D: basic ruby crash, table+caption+insertNode, soft trigger, MutationObserver.
**ВСЕ 4 варианта прошли без краша.** Sony backportировала фикс на 14.23.

### Stage 20D-20F — drawImageFromRect / Fonts / DecompressionStream

**S20D drawImageFromRect OOB (dead):**
- drawImageFromRect и стандартный drawImage clip/fill OOB areas
- 1x1 PNG: transparent (0,0,0,0). 64x64 opaque: fills OOB with black (0,0,0,255)
- Compositor заполняет OOB, не утекает heap data

**S20E TOCTOU + RAB ImageData + Proxy (dead):**
- setTransform dict TOCTOU: getters fires (a,b,c,d,e,f) но не exploitable
- RAB ImageData: PS5 **ОТКЛОНЯЕТ** RAB-backed Uint8ClampedArray в ImageData constructor
- Proxy на DOM: **ОТКЛОНЯЕТСЯ** WebIDL strict instanceof checks

**S20F Crafted Fonts + DecompressionStream (dead):**
- 6 crafted TTF fonts: PS5 font renderer полностью hardened
- Malformed fonts либо не рендерятся, либо рендерятся идентично valid
- DecompressionStream: proper error handling для всех corrupted/truncated данных
- CSS misc: calc(1e308), 200-deep innerHTML, adoptNode — OOM crash (не exploitable)

### Stage 18 — Crafted Image Decoder Probe

13 тестов (IA-IM): crafted PNG/JPEG с испорченными заголовками, truncated data, oversized dimensions.
Цель: decoder оставляет неинициализированные данные или heap pointers в pixel buffer.

### Stage 16 — Streams API + RAB OOB

12 тестов: BYOB reader, CompressionStream, DecompressionStream, TransformStream, Response, BroadcastChannel + RAB resize TOCTOU. Самое перспективное:
- ReadableStream BYOB reader пишет в user-provided buffer — если pull callback ресайзит RAB, возможна OOB write
- CompressionStream/DecompressionStream обрабатывают бинарные данные через внутренние буферы
- Response constructor + RAB shrink до чтения body
- BroadcastChannel structured clone (та же TOCTOU как у structuredClone)

### Stage 15 — 25-test overnight probe (всё dead)

Комплексный тест (T01-T25) с 10-сек watchdog. Результат:
- T07: полный environment dump PS5 (UA, screen, platform, vendor)
- T12: `ta.length=999999` можно overrideить, но internal ops используют slots
- T25: обнаружены CompressionStream, DecompressionStream, ReadableStream, WritableStream, TransformStream, BroadcastChannel
- Все exploitation тесты dead (canvas pattern freed, SVG filters, alpha roundtrip, GC pressure)

### Stage 14 — DataView/Encode/Species (всё dead)

- **DataView (stage14-dv):** DataView auto-tracks RAB resize. Slice имеет TOCTOU на length, но data copy bounds-checked (нули)
- **TextEncoder/Blob (stage14-encode):** encodeInto отклоняет invalid view. Blob([TypedArray]) вызывает toString() (WebKit quirk). crypto.subtle НЕ доступен
- **Species (stage14-species):** Symbol.species срабатывает между length capture и copy, но data copy bounds-checked. Canvas2D.filter НЕ доступен. rAF timestamps integer 15-16ms

### Stage 13 — TypedArray callback TOCTOU (подтверждённые баги, не exploitable)

4 подтверждённых TOCTOU бага в WebKit RAB:
1. **structuredClone RAB** — clone захватывает pre-shrink size/data
2. **TypedArray.filter/reduce/map** — итерируют за shrunk boundary (canonical NaN 0x7ff8000000000000)
3. **TypedArray.slice** — возвращает pre-shrink length array (нули за boundary)
4. **TypedArray.slice + Symbol.species** — species fires между length capture и copy (нули за boundary)

Все баги имеют secondary bounds check на actual data access — raw memory не читается.

### Stage 12 — Stale/Video/OOB (всё dead)

- Canvas stale data, ArrayBuffer stale, ImageData stale — всё зануляется
- MediaSource fMP4 — decoder отклоняет junk payloads
- createImageBitmap crop OOB — clamp к границам

### Stage 11 — FontFace/SVG/Intl/Media

- CSSFontFace iterateClients UAF (CVE-2026-43715) — объекты НЕ фрилятся на 14.23
- SVG/SMIL DOM lifecycle — все манипуляции стабильны
- WebAudio/AudioContext — ОТКЛЮЧЁН
- Доступные API: MediaSource, createImageBitmap, Path2D, Intl.Segmenter, Intl.ListFormat, adoptedStyleSheets

### Мёртвые направления (Stage 8-10)

- Canvas UAF same-type alias — getters возвращают JS объекты, не raw pointers
- RAB valueOf resize races — bounds re-checked после valueOf
- RAB grow/shrink stale data — PS5 зануляет на каждый resize
- ArrayBuffer.slice size confusion — extra bytes = zero
- CVE-2023-42852 YARR regex OOB — пропатчен
- Cross-type spray, FontFaceSet UAF, APNG overread, RAB OOB — всё dead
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
