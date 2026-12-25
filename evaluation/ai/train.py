"""สร้างตัวประเมินจาก H-AIRosettaMP แล้ววัดกับโจทย์ที่กันไว้และกับ CoDET-M4 ตามเกณฑ์ใน criteria.md

    python train.py features.jsonl model.json results.json
"""
import hashlib
import json
import sys

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import GroupKFold

LANGUAGES = ("python", "c", "cpp", "java", "csharp")
BINS = (50, 100, 200, 400)
CLIP = 4.0
MAX_BROKEN = 0.05


def held_out(task: str) -> bool:
    return int(hashlib.sha256(task.encode()).hexdigest(), 16) % 5 == 0


class Data:
    def __init__(self, rows, names):
        self.rows = rows
        self.x = np.array([[r["features"][n] for n in names] for r in rows], float)
        self.x = self.x.reshape(-1, len(names))
        self.y = np.array([r["ai"] for r in rows], int)
        self.tokens = np.array([r["tokens"] for r in rows], int)

    def pick(self, mask):
        out = object.__new__(Data)
        out.rows = [r for r, m in zip(self.rows, mask, strict=True) if m]
        out.x, out.y, out.tokens = self.x[mask], self.y[mask], self.tokens[mask]
        return out


def fit(x, y, c):
    mean, spread = x.mean(0), np.maximum(x.std(0), 1e-6)
    line = LogisticRegression(C=c, class_weight="balanced", max_iter=2000)
    line.fit(np.clip((x - mean) / spread, -CLIP, CLIP), y)
    return mean, spread, line.coef_[0], line.intercept_[0]


def percent(model, x):
    mean, spread, weight, bias = model
    return 100 / (1 + np.exp(-(np.clip((x - mean) / spread, -CLIP, CLIP) @ weight + bias)))


def limit(human, part):
    """ค่าที่โค้ดคนเกินไม่ถึงสัดส่วนนี้ human เรียงจากน้อยไปมาก"""
    edge = human[int(np.ceil(len(human) * (1 - part))) - 1]
    return min(99.99, float(np.floor(edge * 100) / 100 + 0.01))


def auc(y, p, w=None):
    return round(float(roc_auc_score(y, p, sample_weight=w)), 3) if len(set(y)) == 2 else None


def rate(p, limit, w=None):
    return round(100 * float(np.average(p >= limit, weights=w)), 1) if len(p) else None


def by_source(d):
    """ให้น้ำหนักทุกแหล่งเท่ากันภายในกลุ่มคนและกลุ่ม AI"""
    keys = [(r["source"], r["ai"]) for r in d.rows]
    size = {k: keys.count(k) for k in set(keys)}
    return np.array([1 / size[k] for k in keys])


def measure(d, p, high, some, w=None):
    h, a = d.y == 0, d.y == 1
    wh, wa = (None, None) if w is None else (w[h], w[a])
    return {"humans": int(h.sum()), "ai": int(a.sum()), "auc": auc(d.y, p, w),
            "human_high": rate(p[h], high, wh), "human_some": rate(p[h], some, wh),
            "ai_high": rate(p[a], high, wa), "ai_some": rate(p[a], some, wa)}


def bins(d, p, high, some, w=None):
    edges = (*BINS, 10**9)
    out = {}
    for low, top in zip(edges, edges[1:], strict=False):
        m = (d.tokens >= low) & (d.tokens < top)
        out[str(low)] = measure(d.pick(m), p[m], high, some, None if w is None else w[m])
    return out


def main(source, model_path, result_path):
    rows = [json.loads(line) for line in open(source, encoding="utf-8")]
    names = list(rows[0]["features"])
    rows = [r for r in rows if r["tokens"] >= BINS[0] and r["broken"] <= MAX_BROKEN]
    results, models = {}, {}
    for language in LANGUAGES:
        mine = [r for r in rows if r["language"] == language]
        rosetta = [r for r in mine if r["data"] == "rosetta"]
        dev = Data([r for r in rosetta if not held_out(r["task"])], names)
        test = Data([r for r in rosetta if held_out(r["task"])], names)
        outside = Data([r for r in mine if r["data"] == "codet"], names)
        folds = list(GroupKFold(5).split(dev.x, dev.y, [r["task"] for r in dev.rows]))
        best = None
        for c in (0.01, 0.1, 1.0, 10.0):
            p = np.zeros(len(dev.y))
            for a, b in folds:
                p[b] = percent(fit(dev.x[a], dev.y[a], c), dev.x[b])
            if best is None or roc_auc_score(dev.y, p) > best[0]:
                best = (roc_auc_score(dev.y, p), c, p)
        _, c, p = best
        edges = (*BINS, 10**9)
        good = [auc(dev.y[m], p[m]) for low, top in zip(edges, edges[1:], strict=False)
                for m in [(dev.tokens >= low) & (dev.tokens < top)]]
        least = next((low for i, low in enumerate(BINS)
                      if all((v or 0) >= 0.80 for v in good[i:])), None)
        use = least or BINS[0]
        human = np.sort(p[(dev.y == 0) & (dev.tokens >= use)])
        high, some = limit(human, 0.01), limit(human, 0.05)
        model = fit(dev.x, dev.y, c)
        out = {"C": c, "dev_auc_by_length": dict(zip(map(str, BINS), good, strict=True)),
               "least_tokens": least, "high": round(high, 2), "some": round(some, 2),
               "development": measure(dev, p, high, some)}
        test = test.pick(test.tokens >= use)
        q = percent(model, test.x)
        out["test"] = measure(test, q, high, some)
        out["test_by_length"] = bins(test, q, high, some)
        a = out["test"]
        out["pass_A"] = bool(
            least and a["auc"] >= 0.80 and a["human_high"] <= 3 and a["ai_high"] >= 20)
        # calibration: ค่าที่ทำนายเทียบกับสัดส่วนจริงเมื่อคนกับ AI มีอย่างละครึ่ง
        half = np.where(test.y == 1, 0.5 / max(1, test.y.sum()), 0.5 / max(1, (test.y == 0).sum()))
        out["calibration"] = [
            [low, round(float(np.average(q[m], weights=half[m])), 1),
             round(100 * float(np.average(test.y[m], weights=half[m])), 1), int(m.sum())]
            for low in range(0, 100, 20)
            for m in [(q >= low) & (q < low + 20 + (low == 80))] if m.any()]
        if len(outside.rows):
            outside = outside.pick(outside.tokens >= use)
            e, w = percent(model, outside.x), by_source(outside)
            out["external"] = measure(outside, e, high, some, w)
            out["external_by_length"] = bins(outside, e, high, some, w)
            for key in ("source", "model"):
                out["external_by_" + key] = {}
                for v in sorted({r[key] for r in outside.rows}):
                    m = np.array([r[key] == v for r in outside.rows])
                    out["external_by_" + key][v] = measure(outside.pick(m), e[m], high, some)
            b = out["external"]
            out["pass_B"] = bool(
                b["auc"] >= 0.75 and b["human_high"] <= 5 and b["ai_high"] >= 20
                and out["external_by_source"]["cf"]["human_high"] <= 5)
        results[language] = out
        mean, spread, weight, bias = model
        usual = dev.x[(dev.y == 0) & (dev.tokens >= use)].mean(0)
        models[language] = {
            "least_tokens": use, "bias": round(float(bias), 5), "high": round(high, 2),
            "some": round(some, 2), "features": {
                name: {"mean": round(float(mean[i]), 5), "spread": round(float(spread[i]), 5),
                       "weight": round(float(weight[i]), 5), "human": round(float(usual[i]), 5)}
                for i, name in enumerate(names)}}
    outside_ok = all(results[n]["pass_B"] for n in ("python", "cpp", "java"))
    for r in results.values():
        r["shown"] = r["pass_A"] and r.get("pass_B", outside_ok)
    shown = {name: model for name, model in models.items() if results[name]["shown"]}
    json.dump({"version": "rosetta-1", "languages": shown},
              open(model_path, "w", encoding="utf-8"), indent=1)
    json.dump(results, open(result_path, "w", encoding="utf-8"), indent=1)


if __name__ == "__main__":
    main(*sys.argv[1:])
