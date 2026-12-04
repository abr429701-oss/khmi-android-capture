#!/usr/bin/env python3
"""Drive the Khmi Android app on an emulator: probe (explore) or record (film)."""
import subprocess, re, time, os, sys, xml.etree.ElementTree as ET

OUT = "capture"
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, "log.txt"), "a", buffering=1)

def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.write(s + "\n")

def adb(*args, timeout=180, binary=False):
    r = subprocess.run(["adb", *args], capture_output=True, timeout=timeout)
    if binary:
        return r.stdout
    return (r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")).strip()

def shot(name):
    data = adb("exec-out", "screencap", "-p", binary=True)
    p = os.path.join(OUT, name + ".png")
    with open(p, "wb") as f:
        f.write(data)
    log("shot", p, len(data))
    return p

def nodes(keep_xml=None):
    ok = False
    for attempt in range(4):
        adb("shell", "uiautomator", "dump", "/sdcard/ui.xml", timeout=120)
        adb("pull", "/sdcard/ui.xml", "/tmp/ui.xml", timeout=90)
        try:
            tree = ET.parse("/tmp/ui.xml")
            ok = True
            break
        except Exception as e:
            log("dump retry:", e)
            time.sleep(3)
    if not ok:
        return []
    if keep_xml:
        try:
            tree.write(os.path.join(OUT, keep_xml + ".xml"), encoding="unicode")
        except Exception as e:
            log("dumpxml fail", e)
    res = []
    for n in tree.iter("node"):
        m = re.match(r"\[(-?\d+),(-?\d+)\]\[(-?\d+),(-?\d+)\]", n.get("bounds") or "")
        if not m:
            continue
        x1, y1, x2, y2 = map(int, m.groups())
        res.append(dict(text=(n.get("text") or "").strip(), desc=(n.get("content-desc") or "").strip(),
                        cls=n.get("class") or "", clickable=n.get("clickable") == "true",
                        x=(x1 + x2) // 2, y=(y1 + y2) // 2, x1=x1, y1=y1, x2=x2, y2=y2))
    return res

def show(ns, tag=""):
    for n in ns:
        if not (n["text"] or n["desc"]):
            continue
        log(f"NODE {tag} cls={n['cls'].split('.')[-1]} click={int(n['clickable'])} "
            f"({n['x']},{n['y']}) text={n['text'][:60]!r} desc={n['desc'][:40]!r}")

def find(ns, text=None, desc=None, cls=None, clickable=None):
    out = []
    for n in ns:
        if text and text not in n["text"]:
            continue
        if desc and desc not in n["desc"]:
            continue
        if cls and cls not in n["cls"]:
            continue
        if clickable is not None and n["clickable"] != clickable:
            continue
        out.append(n)
    return out

def tap(n, pause=1.2):
    log("tap", repr(n["text"] or n["desc"] or n["cls"]), n["x"], n["y"])
    adb("shell", "input", "tap", str(n["x"]), str(n["y"]))
    time.sleep(pause)

def tap_xy(x, y, pause=1.2):
    log("tap_xy", x, y)
    adb("shell", "input", "tap", str(x), str(y))
    time.sleep(pause)

def key(code, pause=1.0):
    adb("shell", "input", "keyevent", str(code))
    time.sleep(pause)

def swipe(x1, y1, x2, y2, ms=400):
    adb("shell", "input", "swipe", str(x1), str(y1), str(x2), str(y2), str(ms))
    time.sleep(1.0)

def tap_text(ns, text, what="", pause=1.2):
    hits = find(ns, text=text)
    if not hits:
        log("MISS text", repr(text), what)
        return False
    tap(hits[0], pause)
    return True

def dismiss_dialog():
    ns = nodes()
    for label in ["Don.t allow", "Don\u2019t allow", "Allow", "OK", "موافق", "سماح"]:
        hits = find(ns, text=label)
        if hits:
            log("dismiss", label)
            tap(hits[0], 2.0)
            ns = nodes()
    return ns


def home_marker(ns):
    return bool(find(ns, cls="EditText"))

def ensure_home(tries=4):
    for i in range(tries):
        ns = nodes()
        if home_marker(ns):
            return ns
        log("ensure_home: not home (try %d)" % i)
        if not adb("shell", "pidof", "com.khmi.copticdictionary"):
            log("app not running, relaunch")
            adb("shell", "am", "start", "-n", "com.khmi.copticdictionary/.MainActivity")
            time.sleep(12)
            continue
        key(4, 3.0)
    return nodes()

def open_drawer():
    ns = nodes()
    if find(ns, text="المفضلات"):
        return ns
    tap_xy(113, 201, 3.5)
    return nodes()

def goto(label, wait=5.0, tries=2):
    for i in range(tries):
        ensure_home()
        ns = open_drawer()
        hits = find(ns, text=label)
        if hits:
            tap(hits[0], wait)
            return True
        log("goto miss", repr(label), "try", i)
        key(4, 2.0)
    return False

def type_coptic(word, pause=0.9):
    for ch in word:
        ns = nodes()
        hits = [n for n in ns if n["text"] == ch]
        if not hits:
            log("KEY MISS", repr(ch))
            continue
        tap(hits[0], pause)


def probe():
    log("== probe2 start", time.strftime("%H:%M:%S"))
    dismiss_dialog()
    ensure_home()
    ns = nodes("10_home")
    shot("10_home")
    edits = find(ns, cls="EditText")
    if edits:
        tap(edits[0], 2.5)
        ns = nodes("11_search_focus")
        shot("11_search_focus")
        show(ns, "searchfocus")
        kb = find(ns, desc="لوحة المفاتيح القبطية")
        if kb:
            tap(kb[0], 3.0)
            ns = nodes("12_coptic_kb")
            shot("12_coptic_kb")
            show(ns, "kb")
            letters = [n for n in ns if n["text"] and len(n["text"]) == 1 and "\u2c80" <= n["text"] <= "\u2cff"]
            log("LETTERS", len(letters))
            for n in letters:
                log("KEY", n["text"], n["x"], n["y"])
            type_coptic("\u2c6d\u2c8f\u2c99\u2c93")
            shot("13_typed")
            ns = nodes("13_typed")
            show(ns, "typed")
            rows = [n for n in ns if n["clickable"] and n["text"]]
            if rows:
                tap(rows[0], 5.0)
                ns = nodes("14_word")
                shot("14_word")
                show(ns, "word")
    ensure_home()
    for label, tag in [("تعلم القبطية", "20_learn"), ("الكتاب المقدس", "21_bible"),
                       ("المفضلات", "22_favorites"), ("السجل", "23_history"),
                       ("التحميل والمزامنة", "24_download")]:
        if goto(label, 6.0):
            shot(tag)
            show(nodes(tag), tag)
        else:
            shot(tag + "_FAILED")
    ensure_home()
    log("== probe2 done", time.strftime("%H:%M:%S"))

def record():
    log("record mode not written yet")
    sys.exit(1)

if __name__ == "__main__":
    {"probe": probe, "record": record}[sys.argv[1]]()
