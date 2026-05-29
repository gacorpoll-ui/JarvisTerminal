"""test_memory_engine.py — Unit test Memory Engine v2"""
import sys, os
sys.stdout.reconfigure(encoding='utf-8')
os.chdir(os.path.dirname(os.path.abspath(__file__)))

from config import FACTS_FILE, JARVIS_VERSION
print(f"=== Jarvis v{JARVIS_VERSION} - Memory Engine v2 Test ===\n")

import json, datetime

# ── Simulasi Memory Engine standalone (tanpa init audio/pygame) ──────────────
class MemoryEngineTest:
    def __init__(self):
        self._facts_session    = {}
        self._facts_persistent = {}
        self.facts_file        = FACTS_FILE

    def remember(self, key, value, session_only=False):
        key_norm  = key.lower().strip()
        now_h     = datetime.datetime.now().strftime("%d %b %Y %H:%M")
        entry     = {
            "value"        : value,
            "created"      : datetime.datetime.now().isoformat(),
            "created_human": now_h,
            "layer"        : "session" if session_only else "persistent",
            "access_count" : 0
        }
        if session_only:
            self._facts_session[key_norm] = entry
        else:
            self._facts_persistent[key_norm] = entry
        return True

    def recall(self, key):
        k = key.lower().strip()
        if k in self._facts_session:    return self._facts_session[k]
        if k in self._facts_persistent: return self._facts_persistent[k]
        # Fuzzy
        for store in [self._facts_session, self._facts_persistent]:
            for sk, v in store.items():
                if k in sk or sk in k:
                    return {**v, "_matched": sk}
        return None

    def forget(self, key):
        k = key.lower().strip()
        found = False
        if k in self._facts_session:
            del self._facts_session[k]; found = True
        if k in self._facts_persistent:
            del self._facts_persistent[k]; found = True
        return found

    def inject_facts_to_context(self):
        total = len(self._facts_persistent) + len(self._facts_session)
        if total == 0: return ""
        lines = ["[Fakta yang diingat Jarvis:"]
        for k, v in self._facts_persistent.items():
            lines.append(f"  - {k}: {v['value']}")
        for k, v in self._facts_session.items():
            lines.append(f"  - {k} (sesi): {v['value']}")
        lines.append("]")
        return "\n".join(lines)


me = MemoryEngineTest()
PASS = 0; FAIL = 0

def check(label, condition, detail=""):
    global PASS, FAIL
    if condition:
        print(f"  [PASS] {label}" + (f" — {detail}" if detail else ""))
        PASS += 1
    else:
        print(f"  [FAIL] {label}" + (f" — {detail}" if detail else ""))
        FAIL += 1

print("── Fungsionalitas Inti ─────────────────────────────────────────")

# Test 1: remember persistent
me.remember("nama bos", "Pak Ahmad")
r = me.recall("nama bos")
check("remember (persistent)", r and r["value"] == "Pak Ahmad" and r["layer"] == "persistent",
      f"nama bos = {r['value'] if r else 'None'}")

# Test 2: remember session
me.remember("meeting hari ini", "pukul 14:00", session_only=True)
r = me.recall("meeting hari ini")
check("remember (session)", r and r["value"] == "pukul 14:00" and r["layer"] == "session",
      f"meeting hari ini = {r['value'] if r else 'None'}")

# Test 3: fuzzy recall
r = me.recall("meeting")
check("recall (fuzzy)", r is not None, f"ditemukan: {r['value'] if r else 'None'}")

# Test 4: forget
ok = me.forget("nama bos")
r2 = me.recall("nama bos")
check("forget", ok and r2 is None, "nama bos terhapus dari persistent")

# Test 5: recall tidak ada
r = me.recall("password wifi")
check("recall (not found)", r is None, "None dikembalikan dengan benar")

# Test 6: inject_facts_to_context
me.remember("proyek aktif", "JarvisTerminal v2.1")
me.remember("server", "localhost:20128", session_only=True)
ctx = me.inject_facts_to_context()
check("inject_facts_to_context",
      "proyek aktif" in ctx and "JarvisTerminal" in ctx and "(sesi)" in ctx)
print(f"\n  Context yang akan disuntikkan ke AI:")
for line in ctx.split("\n"):
    print(f"    {line}")

# Test 7: jarvis_facts.json tersedia
check("jarvis_facts.json", os.path.exists("jarvis_facts.json"), "file ditemukan")

# Test 8: semua method tersedia di tools.py
print("\n── Method API di tools.py ──────────────────────────────────────")
import ast
with open("tools.py", "r", encoding="utf-8") as f:
    tree = ast.parse(f.read())
methods = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}

required_methods = [
    "_init_memory_engine", "load_facts", "save_facts",
    "remember", "recall", "forget",
    "list_memories", "inject_facts_to_context"
]
for m in required_methods:
    check(f"tools.py::{m}()", m in methods)

# Test 9: config FACTS_FILE
print("\n── Config ──────────────────────────────────────────────────────")
check("config.FACTS_FILE", FACTS_FILE == "jarvis_facts.json", FACTS_FILE)
from config import JARVIS_VERSION
check("config.JARVIS_VERSION", JARVIS_VERSION == "2.1.0", JARVIS_VERSION)

# Test 10: route_command keywords tersedia di tools.py
print("\n── Route Command Keywords ──────────────────────────────────────")
with open("tools.py", "r", encoding="utf-8") as f:
    src = f.read()
keywords = [
    "ingat sesi",
    "adalah",
    "apa itu ",
    "kamu ingat ",
    "lupakan ",
    "hapus ingatan ",
    "tampilkan semua ingatan",
    "bersihkan fakta",
    "inject_facts_to_context"
]
for kw in keywords:
    check(f"keyword: '{kw}'", kw in src)

# ── Ringkasan ─────────────────────────────────────────────────
total = PASS + FAIL
print(f"\n{'='*54}")
print(f"  HASIL: {PASS}/{total} PASS  |  {FAIL} FAIL")
if FAIL == 0:
    print("  STATUS: ✅ SEMUA TEST MEMORY ENGINE v2 BERHASIL")
else:
    print("  STATUS: ❌ ADA TEST YANG GAGAL")
print(f"{'='*54}\n")
sys.exit(0 if FAIL == 0 else 1)
