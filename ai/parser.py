"""Floor plan image -> structured JSON (walls, rooms w/ polygons, doors, windows), metres."""
import cv2, numpy as np
try:
    import pytesseract  # optional OCR for arbitrary fonts
except Exception:
    pytesseract = None

FONT = cv2.FONT_HERSHEY_SIMPLEX
LABELS = ["BEDROOM", "LIVING ROOM", "KITCHEN", "BATHROOM", "TOILET", "HALL", "OFFICE", "OPEN OFFICE",
          "MEETING", "RECEPTION", "STORE", "DINING", "STUDY"]
KEYS = {"bed": "Bedroom", "kitchen": "Kitchen", "bath": "Bathroom", "toilet": "Toilet", "living": "Living Room",
        "hall": "Hall", "office": "Office", "dining": "Dining Room", "meeting": "Meeting", "store": "Store"}

def _norm(m):
    pts = cv2.findNonZero(m)
    if pts is None:
        return None
    x, y, w, h = cv2.boundingRect(pts)
    m = cv2.resize(m[y:y + h, x:x + w], (128, 24), interpolation=cv2.INTER_AREA)
    return cv2.dilate(m, np.ones((3, 3), np.uint8)) > 40

def _tpl(t):
    (w, h), _ = cv2.getTextSize(t, FONT, 0.6, 1)
    im = np.zeros((h + 12, w + 12), np.uint8); cv2.putText(im, t, (6, h + 4), FONT, 0.6, 255, 1, cv2.LINE_AA)
    return _norm((im > 40).astype(np.uint8) * 255)
TPL = {l: _tpl(l) for l in LABELS}

def read_label(txt):
    """Template-match the room's text pixels against known labels (offline 'OCR' for standard fonts)."""
    a = _norm(txt)
    if a is None or a.sum() < 20:
        return None
    sc = {l: (a & t).sum() / max(1, (a | t).sum()) for l, t in TPL.items()}
    b = max(sc, key=sc.get)
    return b.title() if sc[b] > 0.4 else None

def _ocr(gray, box):
    if not pytesseract:
        return None
    x, y, w, h = box
    try:
        t = pytesseract.image_to_string(gray[y:y + h, x:x + w]).lower()
    except Exception:
        return None
    return next((v for k, v in KEYS.items() if k in t), None)

def _rects(mask):
    cs, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    return [cv2.boundingRect(c) for c in cs]

def parse(data: bytes, width_m: float = None, ppm: float = 50.0) -> dict:
    img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Could not read image")
    s = 800 / max(img.shape[:2])
    img = cv2.resize(img, None, fx=s, fy=s)
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    if gray.mean() < 110:                       # dark background -> invert
        gray = 255 - gray
    gray = cv2.divide(gray, cv2.medianBlur(gray, 51), scale=255)   # remove uneven lighting (scans/photos)
    _, bw = cv2.threshold(cv2.GaussianBlur(gray, (5, 5), 0), 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    # adaptive wall thickness from the distance transform (no fixed 8px assumption)
    dt = cv2.distanceTransform(bw, cv2.DIST_L2, 3); v = dt[dt > 0]
    t = 2 * np.percentile(v, 95) if v.size else 8
    k = max(3, int(round(t * 0.6)))
    walls = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
    hm = cv2.morphologyEx(walls, cv2.MORPH_OPEN, np.ones((1, 16), np.uint8))
    vm = cv2.morphologyEx(walls, cv2.MORPH_OPEN, np.ones((16, 1), np.uint8))
    wm = cv2.bitwise_or(hm, vm)
    if not wm.any():
        raise ValueError("No walls found - use a plan with dark walls on a light background")
    ys, xs = np.where(wm > 0); bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()
    if width_m:                                  # scale calibration from real building width
        ppm = (bx1 - bx0 + 1) / float(width_m)
    # openings = gaps in walls
    def cl(m, ker):  # close along a wall's own direction only (keeps parallel corridors open)
        pd = cv2.copyMakeBorder(m, 100, 100, 100, 100, cv2.BORDER_CONSTANT, value=0)
        return cv2.morphologyEx(pd, cv2.MORPH_CLOSE, np.ones(ker, np.uint8))[100:-100, 100:-100]
    closed = cv2.bitwise_or(wm, cv2.bitwise_or(cl(hm, (1, 90)), cl(vm, (90, 1))))
    # diagonal walls: thick strokes left over after removing horizontal/vertical ones
    res = cv2.morphologyEx(cv2.subtract(walls, cv2.dilate(wm, np.ones((3, 3), np.uint8))), cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
    dmask, diag_px = np.zeros_like(wm), []
    for c in cv2.findContours(res, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        (rx, ry), (rw, rh), ang = cv2.minAreaRect(c)
        L, Th = max(rw, rh), max(1, min(rw, rh))
        if L >= 35 and L / Th >= 3:
            cv2.drawContours(dmask, [c], -1, 255, -1); diag_px.append((rx, ry, L, Th, ang + (90 if rw < rh else 0)))
    dmask = cv2.dilate(dmask, np.ones((5, 5), np.uint8))
    gaps = cv2.morphologyEx(cv2.subtract(closed, wm), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    closed = cv2.bitwise_or(closed, dmask)   # after gap extraction so diagonal walls are never mistaken for openings
    gap_boxes = [r for r in _rects(gaps) if 20 <= max(r[2], r[3]) <= 130 and min(r[2], r[3]) <= 24]
    # rooms = enclosed free space
    n, lab, st, _ = cv2.connectedComponentsWithStats(cv2.bitwise_not(closed), connectivity=4)
    H, W = gray.shape
    raw = []
    for i in range(1, n):
        x, y, w, h, a = [int(q) for q in st[i]]
        if a < 2500 or x == 0 or y == 0 or x + w >= W or y + h >= H:
            continue
        raw.append((x, y, w, h, a, i))
    raw.sort(key=lambda r: -r[4])
    guess = ["Living Room", "Kitchen"] + ["Bedroom"] * 10
    rooms = []
    for j, (x, y, w, h, a, i) in enumerate(raw):
        m = (lab == i).astype(np.uint8) * 255
        name = read_label(cv2.bitwise_and((gray < 180).astype(np.uint8) * 255, cv2.erode(m, np.ones((9, 9), np.uint8)))); src = "template"
        if not name:
            name, src = _ocr(gray, (x, y, w, h)), "ocr"
        if not name:
            name, src = ("Bathroom" if (j == len(raw) - 1 and len(raw) > 3) else guess[j]), "heuristic"
        c = max(cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0], key=cv2.contourArea)
        poly = cv2.approxPolyDP(c, 3, True).reshape(-1, 2)
        _, _, _, pt = cv2.minMaxLoc(cv2.distanceTransform(m, cv2.DIST_L2, 3))   # point deepest inside room
        rooms.append({"id": j, "name": name, "source": src, "x": x / ppm, "y": y / ppm, "w": w / ppm, "h": h / ppm,
                      "area": round(a / ppm ** 2, 1), "cx": pt[0] / ppm, "cy": pt[1] / ppm,
                      "poly": [[float(px) / ppm, float(py) / ppm] for px, py in poly], "connects": []})
    l2r = {r[5]: j for j, r in enumerate(raw)}
    doors, windows = [], []
    for (x, y, w, h) in gap_boxes:
        cx, cy = x + w / 2, y + h / 2
        base = {"x": x / ppm, "y": y / ppm, "w": w / ppm, "h": h / ppm, "cx": cx / ppm, "cy": cy / ppm}
        if bw[y:y + h, x:x + w].mean() / 255 > 0.15:      # thin glazing line inside the gap = window
            windows.append({"id": len(windows), **base}); continue
        probes = [(cx, cy - 14), (cx, cy + 14), (cx - 14, cy), (cx + 14, cy)]
        near = sorted({l2r[int(lab[int(py), int(px)])] for px, py in probes
                       if 0 <= px < W and 0 <= py < H and int(lab[int(py), int(px)]) in l2r})
        if len(near) == 2:
            rooms[near[0]]["connects"].append(near[1]); rooms[near[1]]["connects"].append(near[0])
        outer = int(lab[0, 0])   # background component = outside the building
        ext = any(0 <= px < W and 0 <= py < H and int(lab[int(py), int(px)]) == outer for px, py in probes)
        doors.append({"id": len(doors), **base, "exit": bool(ext), "rooms": near})
    return {"size": {"width": W / ppm, "height": H / ppm}, "scale_ppm": round(ppm, 2),
            "walls": [{"x": x / ppm, "y": y / ppm, "w": w / ppm, "h": h / ppm} for x, y, w, h in _rects(hm) + _rects(vm)],
            "diag_walls": [{"cx": a / ppm, "cy": b / ppm, "len": L / ppm, "th": T / ppm, "angle": g} for a, b, L, T, g in diag_px],
            "rooms": rooms, "doors": doors, "windows": windows}
