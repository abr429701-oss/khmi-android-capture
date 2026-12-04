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

def probe():
    log("== probe start", time.strftime("%H:%M:%S"))
    dismiss_dialog()
    time.sleep(3)
    ns = nodes("00_home")
    shot("00_home")
    log("wm size:", adb("shell", "wm", "size"), "density:", adb("shell", "wm", "density"))
    show(ns, "home")
    top = [n for n in ns if n["clickable"] and n["y2"] < 450]
    log("TOPCLICK count", len(top))
    for n in sorted(top, key=lambda z: z["x"]):
        log("TOPCLICK", n["x"], n["y"], repr(n["text"]), repr(n["desc"]), n["cls"].split(".")[-1])
    # open the drawer: menu button is the first header child (right side in RTL)
    if top:
        tap(sorted(top, key=lambda z: -z["x"])[0], 2.0)
        ns2 = nodes("01_drawer")
        shot("01_drawer")
        show(ns2, "drawer")
    else:
        ns2 = ns
    # tour each drawer destination
    for label, tag in [("تداريب", "02_training"), ("تعلم القبطية", "03_learn"),
                       ("الكتاب المقدس", "04_bible"), ("المفضلات", "05_favorites"),
                       ("السجل", "06_history"), ("التحميل والمزامنة", "07_download")]:
        cur = nodes()
        if not find(cur, text=label):
            # reopen drawer
            top2 = [n for n in cur if n["clickable"] and n["y2"] < 450]
            if top2:
                tap(sorted(top2, key=lambda z: -z["x"])[0], 2.0)
                cur = nodes()
        if tap_text(cur, label, tag, 4.0):
            shot(tag)
            ns3 = nodes(tag)
            show(ns3, tag)
            key(4, 2.5)  # back
    # search flow
    ns = nodes()
    edits = find(ns, cls="EditText")
    log("EDIT count", len(edits))
    if edits:
        tap(edits[0], 1.5)
        shot("08_search_focus")
        ns = nodes("08_search_focus")
        show(ns, "searchfocus")
        kb = find(ns, desc="لوحة المفاتيح القبطية")
        log("KB btn", len(kb))
        if kb:
            tap(kb[0], 1.5)
            shot("09_coptic_kb")
            ns = nodes("09_coptic_kb")
            show(ns, "coptic_kb")
            letters = [n for n in ns if n["text"] and any("\u2c80" <= c <= "\u2cff" for c in n["text"])]
            log("LETTERS", len(letters))
            for n in letters[:40]:
                log("KEY", repr(n["text"]), n["x"], n["y"])
            for n in letters[:3]:
                tap(n, 0.6)
            shot("10_typed")
            ns = nodes("10_typed")
            show(ns, "typed")
            rows = [n for n in ns if n["clickable"] and n["text"]]
            if rows:
                tap(rows[0], 3.0)
                shot("11_word")
                show(nodes("11_word"), "word")
    log("== probe done", time.strftime("%H:%M:%S"))

def record():
    log("record mode not written yet")
    sys.exit(1)

if __name__ == "__main__":
    {"probe": probe, "record": record}[sys.argv[1]]()
