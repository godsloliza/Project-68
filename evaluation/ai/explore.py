"""หาสาเหตุหลังเห็นผลแล้ว ใช้อธิบายเท่านั้น ไม่ใช้เลือกตัวประเมิน

    python explore.py features.jsonl
"""
import json
import random
import sys

import numpy as np
from train import MAX_BROKEN, Data, auc, by_source, fit, held_out, percent, rate

HABITS = ("tab_indent", "indent_four", "lone_brace", "operator_space", "comma_space",
          "name_snake", "name_camel", "name_single")
FAR = 0.6
rows = [json.loads(line) for line in open(sys.argv[1], encoding="utf-8")]
names = list(rows[0]["features"])
rows = [r for r in rows if r["tokens"] >= 50 and r["broken"] <= MAX_BROKEN]
keep = [i for i, name in enumerate(names) if name not in ("blank", "trailing_space")]
print("ไม่ใช้บรรทัดว่างและช่องว่างท้ายบรรทัด")
for language in ("python", "cpp", "java"):
    mine = [r for r in rows if r["language"] == language]
    rosetta = [r for r in mine if r["data"] == "rosetta"]
    dev = Data([r for r in rosetta if not held_out(r["task"])], names)
    test = Data([r for r in rosetta if held_out(r["task"])], names)
    outside = Data([r for r in mine if r["data"] == "codet"], names)
    blank = names.index("blank")
    print(language, "บรรทัดว่างของคน rosetta/codet",
          round(dev.x[dev.y == 0][:, blank].mean(), 3),
          round(outside.x[outside.y == 0][:, blank].mean(), 3))
    model = fit(dev.x[:, keep], dev.y, 1.0)
    limit = np.quantile(percent(model, dev.x[dev.y == 0][:, keep]), 0.99)
    found, weight = percent(model, outside.x[:, keep]), by_source(outside)
    human = outside.y == 0
    print("  AUC ที่กันไว้", auc(test.y, percent(model, test.x[:, keep])),
          "ภายนอก", auc(outside.y, found, weight),
          "คนขึ้นผิด", rate(found[human], limit, weight[human]),
          "พบ AI", rate(found[~human], limit, weight[~human]))

print("เทียบโปรแกรมหนึ่งกับอีกสามโปรแกรมของคนอื่น พบลักษณะที่ต่างอย่างน้อย 1, 2 อย่าง (%)")
order = random.Random(1)
for language in ("python", "c", "cpp", "java", "csharp"):
    humans = [r["features"] for r in rows
              if r["language"] == language and not r["ai"] and r["data"] == "rosetta"]
    counts = []
    for _ in range(4000):
        new, *old = order.sample(humans, 4)
        counts.append(sum(new[n] >= max(o[n] for o in old) + FAR
                          or new[n] <= min(o[n] for o in old) - FAR for n in HABITS))
    print(language, [round(100 * sum(c >= k for c in counts) / 4000, 1) for k in (1, 2)])
