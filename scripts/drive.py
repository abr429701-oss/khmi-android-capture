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

SCALE = [1.0]

def tap_xy(x, y, pause=1.2):
    X, Y = int(round(x * SCALE[0])), int(round(y * SCALE[0]))
    log("tap_xy", x, y, "->", X, Y)
    adb("shell", "input", "tap", str(X), str(Y))
    time.sleep(pause)

def init_scale():
    out = adb("shell", "wm", "size")
    hits = re.findall(r"(\d+)x(\d+)", out)
    if hits:
        SCALE[0] = int(hits[-1][0]) / 1080.0
    log("scale", SCALE[0], out.replace("\n", " | "))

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
    return bool(find(ns, text="Coptic Dictionary"))

def ensure_home(tries=5):
    for i in range(tries):
        ns = nodes()
        if home_marker(ns):
            return ns
        focus = adb("shell", "dumpsys", "window", "|", "grep", "mCurrentFocus")
        log("ensure_home: not home (try %d) focus=%s" % (i, focus[:90]))
        if "com.khmi.copticdictionary" not in focus:
            adb("shell", "am", "start", "-n", "com.khmi.copticdictionary/.MainActivity")
            time.sleep(20)
            continue
        key(4, 3.0)
    return nodes()

def open_drawer():
    ns = nodes()
    if find(ns, text="عن التطبيق"):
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
            after = nodes()
            if not home_marker(after):
                return True
            log("goto opened nothing", repr(label))
            return False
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
    init_scale()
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

REC = {"proc": None, "name": None}

def rec_start(name, limit=175):
    p = subprocess.Popen(["adb", "shell", f"screenrecord --bit-rate 12000000 --time-limit {limit} /sdcard/{name}.mp4"],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    REC["proc"] = p
    REC["name"] = name
    log("REC start", name)
    time.sleep(1.5)

def rec_stop():
    adb("shell", "pkill", "-INT", "screenrecord")
    try:
        REC["proc"].wait(timeout=25)
    except Exception:
        pass
    name = REC["name"]
    adb("pull", f"/sdcard/{name}.mp4", f"capture/{name}.mp4", timeout=300)
    log("REC stop", name, adb("shell", "ls", "-l", f"/sdcard/{name}.mp4"))

def tap_desc(ns, desc, what="", pause=2.0):
    hits = find(ns, desc=desc)
    if not hits:
        log("MISS desc", repr(desc), what)
        return False
    tap(hits[0], pause)
    return True

def word_rows(ns):
    rows = []
    for n in ns:
        if not n["clickable"]:
            continue
        if not (950 < n["y"] < 1860):
            continue
        blob = n["text"] + n["desc"]
        if not blob:
            continue
        if "الحروف القبطية" in blob or "لوحة المفاتيح" in blob or "تصفية" in blob:
            continue
        rows.append(n)
    return rows

def sheet_button(ns, needle):
    for n in ns:
        if n["clickable"] and needle in (n["desc"] + " " + n["text"]):
            return n
    return None

def record():
    log("== record start", time.strftime("%H:%M:%S"))
    init_scale()
    dismiss_dialog()
    ensure_home()
    time.sleep(2)

    # 1 home + coptic search
    rec_start("rec1")
    time.sleep(3)
    ns = nodes()
    edits = find(ns, cls="EditText")
    if edits:
        tap(edits[0], 2.5)
        ns = nodes()
        tap_desc(ns, "لوحة المفاتيح القبطية", "kb open", 3.0)
        ns = nodes()
        e2 = find(ns, cls="EditText")
        if e2:
            tap(e2[0], 1.5)
        type_coptic("\u2c9b\u2c9f\u2ca9\u2ca7\u2c89", 1.2)
        time.sleep(3.0)
        ns = nodes()
        e3 = find(ns, cls="EditText")
        log("field now:", e3[0]["text"] if e3 else "none")
    rec_stop()
    shot("30_results")

    # 2 word page: audio + favourite
    ns = nodes("31_results")
    rows = word_rows(ns)
    log("rows", len(rows))
    if rows:
        rec_start("rec2")
        tap(rows[0], 5.0)
        ns = nodes("32_word")
        shot("32_word")
        show(ns, "word")
        if not tap_text(ns, "استمع للكلمة", "audio", 6.0):
            tap_desc(ns, "صوت", "audio2", 4.0)
        ns = nodes()
        if not tap_text(ns, "حفظ", "fav", 3.0):
            tap_desc(ns, "حفظ", "fav2", 3.0)
        time.sleep(1.5)
        rec_stop()
        key(4, 3.0)

    # 3 favourites + history
    rec_start("rec3")
    if goto("المفضلات", 6.0):
        time.sleep(4)
    ensure_home()
    if goto("السجل", 6.0):
        time.sleep(4)
    rec_stop()

    # 4 learn coptic
    ensure_home()
    rec_start("rec4")
    if goto("تعلم القبطية", 7.0):
        time.sleep(4)
        swipe(540, 1700, 540, 900)
        time.sleep(2)
        ns = nodes("40_learn")
        shot("40_learn")
        rows = [n for n in ns if n["clickable"] and n["text"] and n["y"] > 800]
        if rows:
            tap(rows[0], 7.0)
            shot("41_lesson")
            time.sleep(3)
            key(4, 3.0)
    rec_stop()

    # 5 bible
    ensure_home()
    rec_start("rec5")
    if goto("الكتاب المقدس", 7.0):
        time.sleep(4)
        ns = nodes("50_bible")
        shot("50_bible")
        show(ns, "bible")
        cells = [n for n in ns if n["clickable"] and n["y"] > 800]
        if cells:
            tap(cells[0], 5.0)
            shot("51_bible_book")
            ns = nodes("51_bible_book")
            cells = [n for n in ns if n["clickable"] and n["y"] > 700]
            if cells:
                tap(cells[0], 7.0)
                shot("52_bible_chapter")
                time.sleep(3)
                key(4, 3.0)
            key(4, 3.0)
    rec_stop()

    # 6 games
    ensure_home()
    rec_start("rec6")
    if goto("تداريب", 7.0):
        time.sleep(4)
        ns = nodes("60_training")
        if tap_text(ns, "ترتيب الحروف", "scramble", 7.0):
            shot("61_game")
            time.sleep(3)
            key(4, 3.0)
    rec_stop()

    # 7 audio download to completion
    ensure_home()
    tap_xy(967, 201, 3.5)          # header sync/download sheet
    ns = nodes("70_sheet")
    shot("70_sheet")
    show(ns, "sheet")
    started = False
    btn = sheet_button(ns, "تحميل الصوتيات") or sheet_button(ns, "تنزيل حزمة") or sheet_button(ns, "إعادة التنزيل")
    if btn is None:
        tap_xy(967, 201, 4.0)
        ns = nodes("70_sheet2")
        shot("70_sheet2")
        btn = sheet_button(ns, "تحميل الصوتيات") or sheet_button(ns, "تنزيل حزمة") or sheet_button(ns, "إعادة التنزيل")
    if btn is not None:
        tap(btn, 5.0)
        started = True
    log("download started", started)
    rec_start("rec7")
    time.sleep(25)
    rec_stop()
    # wait for completion
    done = False
    t0 = time.time()
    while time.time() - t0 < 3600:
        ns = nodes()
        texts = " | ".join(n["text"] for n in ns if n["text"])
        if "اكتمل" in texts:
            done = True
            break
        log("waiting download", int(time.time() - t0), texts[-260:])
        time.sleep(20)
    log("download done", done, int(time.time() - t0))
    shot("71_download_state")
    rec_start("rec8")
    time.sleep(9)
    rec_stop()
    key(4, 3.0)

    # 8 offline reopen
    adb("shell", "cmd", "connectivity", "airplane-mode", "enable")
    time.sleep(4)
    log("ping offline:", adb("shell", "ping", "-c", "1", "-W", "3", "8.8.8.8", timeout=40))
    adb("shell", "am", "force-stop", "com.khmi.copticdictionary")
    time.sleep(3)
    rec_start("rec9")
    adb("shell", "am", "start", "-n", "com.khmi.copticdictionary/.MainActivity")
    time.sleep(30)
    ns = nodes("80_offline_home")
    shot("80_offline_home")
    edits = find(ns, cls="EditText")
    if edits:
        tap(edits[0], 2.5)
        ns = nodes()
        tap_desc(ns, "لوحة المفاتيح القبطية", "kb offline", 3.0)
        ns = nodes()
        e2 = find(ns, cls="EditText")
        if e2:
            tap(e2[0], 1.5)
        type_coptic("\u2c9b\u2c9f\u2ca9\u2ca7\u2c89", 1.2)
        time.sleep(4)
        shot("81_offline_results")
    rec_stop()
    adb("shell", "cmd", "connectivity", "airplane-mode", "disable")
    log("== record done", time.strftime("%H:%M:%S"))


def open_sync_sheet():
    ns = nodes()
    cands = [n for n in ns if n["clickable"] and n["y"] < 300 and n["x"] > 600]
    for n in sorted(cands, key=lambda z: -z["x"]):
        tap(n, 3.5)
        ns2 = nodes()
        if find(ns2, text="آخر تحديث") or find(ns2, text="بلا إنترنت") or find(ns2, text="ملف صوتي"):
            return ns2
        log("sheet not open after tap", n["x"], n["y"])
    return nodes()

def download():
    log("== download pass start", time.strftime("%H:%M:%S"))
    init_scale()
    dismiss_dialog()
    ensure_home()
    ns = open_sync_sheet()
    shot("90_sheet"); show(ns, "sheet")
    btn = sheet_button(ns, "تحميل الصوتيات") or sheet_button(ns, "تنزيل حزمة") or sheet_button(ns, "استكمال التنزيل")
    if btn is None:
        ensure_home(); ns = open_drawer()
        if tap_text(ns, "التحميل والمزامنة", "download screen", 6.0):
            ns = nodes("91_download_screen"); shot("91_download_screen"); show(ns, "dlscreen")
            btn = sheet_button(ns, "تحميل الصوتيات") or sheet_button(ns, "تنزيل") or sheet_button(ns, "استكمال")
    log("button", btn)
    if btn is None:
        shot("99_no_button"); return
    tap(btn, 6.0)
    ns = nodes("92_after_start"); shot("92_after_start"); show(ns, "started")
    rec_start("rec7"); time.sleep(30); rec_stop()
    t0 = time.time(); done = False
    while time.time() - t0 < 4200:
        ns = nodes()
        texts = " | ".join(n["text"] for n in ns if n["text"])
        if "اكتمل" in texts:
            done = True; break
        log("waiting", int(time.time() - t0), texts[-200:])
        time.sleep(25)
    log("done", done, int(time.time() - t0))
    shot("93_state")
    rec_start("rec8"); time.sleep(15); rec_stop()
    key(4, 3.0)
    adb("shell", "cmd", "connectivity", "airplane-mode", "enable"); time.sleep(5)
    log("ping:", adb("shell", "ping", "-c", "1", "-W", "3", "8.8.8.8", timeout=40))
    adb("shell", "am", "force-stop", "com.khmi.copticdictionary"); time.sleep(3)
    rec_start("rec9")
    adb("shell", "am", "start", "-n", "com.khmi.copticdictionary/.MainActivity")
    time.sleep(35)
    dismiss_dialog()
    ns = ensure_home()
    ns = nodes("94_offline_home"); shot("94_offline_home")
    edits = find(ns, cls="EditText")
    if edits:
        tap(edits[0], 2.5); ns = nodes()
        tap_desc(ns, "لوحة المفاتيح القبطية", "kb", 3.0)
        ns = nodes(); e2 = find(ns, cls="EditText")
        if e2:
            tap(e2[0], 1.5)
        type_coptic("\u2c9b\u2c9f\u2ca9\u2ca7\u2c89", 1.2)
        time.sleep(4); shot("95_offline_results")
    rec_stop()
    adb("shell", "cmd", "connectivity", "airplane-mode", "disable")
    log("== download pass done", time.strftime("%H:%M:%S"))


WORD = "\u2c81\u2c85\u2c81\u2ca1\u2c8f"  # ⲁⲅⲁⲡⲏ

def result_count(ns):
    for n in ns:
        if "نتيج" in n["text"] or "نتائج" in n["text"]:
            return n["text"]
    return "none"

def search_word(tag):
    ns = nodes()
    edits = find(ns, cls="EditText")
    if edits:
        tap(edits[0], 2.5)
        ns = nodes()
        tap_desc(ns, "لوحة المفاتيح القبطية", "kb open", 3.0)
        ns = nodes()
        e2 = find(ns, cls="EditText")
        if e2:
            tap(e2[0], 1.5)
        type_coptic(WORD, 1.2)
        time.sleep(3.0)
        ns = nodes(tag + "_results")
        shot(tag + "_results")
        e3 = find(ns, cls="EditText")
        log("FIELD", tag, e3[0]["text"] if e3 else "none")
        log("COUNT", tag, result_count(ns))
        for r in word_rows(ns):
            log("ROW", tag, repr(r["text"]), repr(r["desc"]), r["x"], r["y"])
        return ns
    log("no edit field")
    return ns

def word():
    log("== word pass start", time.strftime("%H:%M:%S"))
    init_scale()
    adb("shell", "pm", "grant", "com.khmi.copticdictionary", "android.permission.POST_NOTIFICATIONS")
    dismiss_dialog()
    ensure_home()
    time.sleep(2)
    adb("shell", "pm", "grant", "com.khmi.copticdictionary", "android.permission.POST_NOTIFICATIONS")
    rec_start("w1")
    time.sleep(3)
    ns = search_word("w_online")
    rec_stop()
    rows = [n for n in ns if n["clickable"] and n["desc"].startswith(WORD)]
    log("rows", len(rows), [r["desc"] for r in rows])
    if rows:
        rec_start("w2")
        time.sleep(1.5)
        tap(rows[0], 5.0)
        ns = nodes("w_word"); shot("w_word"); show(ns, "word")
        if not tap_text(ns, "استمع للكلمة", "audio", 9.0):
            tap_desc(ns, "صوت", "audio2", 6.0)
        shot("w_after_play")
        ns = nodes()
        if not tap_text(ns, "حفظ", "fav", 3.0):
            tap_desc(ns, "حفظ", "fav2", 3.0)
        shot("w_after_save")
        time.sleep(1.5)
        rec_stop()
        key(4, 3.0)
    ensure_home()
    adb("shell", "cmd", "connectivity", "airplane-mode", "enable"); time.sleep(5)
    log("ping:", adb("shell", "ping", "-c", "1", "-W", "3", "8.8.8.8", timeout=40))
    adb("shell", "am", "force-stop", "com.khmi.copticdictionary"); time.sleep(3)
    rec_start("w3")
    adb("shell", "am", "start", "-n", "com.khmi.copticdictionary/.MainActivity")
    time.sleep(22)
    ensure_home()
    shot("w_offline_home")
    time.sleep(2)
    search_word("w_offline")
    time.sleep(3)
    rec_stop()
    adb("shell", "cmd", "connectivity", "airplane-mode", "disable")
    log("== word pass done", time.strftime("%H:%M:%S"))

if __name__ == "__main__":
    {"probe": probe, "record": record, "download": download, "word": word}[sys.argv[1]]()
