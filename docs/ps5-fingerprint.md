# PS5 Browser Fingerprint (FW 14.23)

## Browser Engine
- **WebKit 605.1.15** / Safari Version 17.0
- Based on Safari 17.0 (released Sep 2023)
- Sony likely froze WebKit at this version for FW 14.x

## JavaScript
- Full ES2022+: BigInt, Proxy, Symbol, WeakRef, FinalizationRegistry
- Optional chaining, nullish coalescing, private class fields
- RegExp lookbehind, Set methods (union)
- **JIT: likely enabled** (Function constructor works)
- Little-endian
- hardwareConcurrency: 4

## DISABLED (attack surface reduction by Sony)
- ❌ WebAssembly
- ❌ SharedArrayBuffer
- ❌ WebGL
- ❌ ServiceWorker
- ❌ indexedDB
- ❌ OffscreenCanvas
- ❌ Gamepad API
- ❌ Top-level await
- ❌ ArrayBuffer.transfer
- ❌ import.meta

## ENABLED (useful for exploitation)
- ✅ fetch, WebSocket, Worker, SharedWorker
- ✅ localStorage, sessionStorage
- ✅ ArrayBuffer, DataView, TypedArrays
- ✅ Atomics (without SharedArrayBuffer)
- ✅ Streams (Readable/Writable/Transform/Compression)
- ✅ crypto (but not SubtleCrypto)
- ✅ BroadcastChannel, MessageChannel
- ✅ Proxy, Reflect

## Display
- Screen: 1920x1080 @1x
- Browser window: 1540x810
- Color depth: 24-bit

## Navigator
- Platform: "PlayStation 5"
- Vendor: "Sony Interactive Entertainment Inc."
- Language: ru-RU
- Cookies: enabled
- PDF viewer: enabled (interesting!)
- webdriver: false

## Potential CVEs for WebKit 605.1.15 / Safari 17.0

### HIGH PRIORITY
1. **CVE-2024-23222** - Type confusion in JIT
   - Affects iOS 17.2 and earlier (Safari 17.x)
   - Gives arbitrary read/write
   - Used in Coruna exploit kit
   - Patched in iOS 17.3 (Jan 2024) — PS5 may NOT have this patch

2. **CVE-2024-44308** - Type confusion in DFG JIT
   - Register allocation bug
   - Public PoC leaks structure IDs
   - Patched late 2024

3. **CVE-2023-41993** - WebKit processing issue
   - Actively exploited in the wild
   - Affects Safari 17.0 specifically
   - Public exploit exists

### MEDIUM PRIORITY
4. **CVE-2025-43529** - Use-after-free in DFG JIT
   - Write barrier bug, GC frees live objects
   - Public PoC with addrof/fakeobj
   - May be too new for PS5's WebKit version

5. **CVE-2025-31277** - JIT type confusion
   - Part of DarkSword chain

6. **CVE-2024-23280** - Fingerprinting flaw
   - Fixed in Safari 17.4
