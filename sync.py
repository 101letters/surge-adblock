#!/usr/bin/env python3
"""个人使用：拉取上游模块，统一命名/分类后写入 modules/。脚本地址保持指向上游。"""
import json, re, urllib.request, pathlib
root = pathlib.Path(__file__).parent
out = root / "modules"; out.mkdir(exist_ok=True)
catalog = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
for item in catalog:
    name = f"[{item['category']}] {item['app']}"
    try:
        text = urllib.request.urlopen(item["url"], timeout=30).read().decode("utf-8", "ignore")
    except Exception as e:
        print("FAIL", name, e); continue
    if re.search(r"^#!name=", text, re.M):
        text = re.sub(r"^#!name=.*$", f"#!name={name}", text, count=1, flags=re.M)
    else:
        text = f"#!name={name}\n" + text
    if re.search(r"^#!category=", text, re.M):
        text = re.sub(r"^#!category=.*$", f"#!category={item['category']}", text, count=1, flags=re.M)
    else:
        text = text.replace(f"#!name={name}", f"#!name={name}\n#!category={item['category']}", 1)
    fname = f"{item['category']}-{item['app']}.sgmodule"
    (out / fname).write_text(text, encoding="utf-8")
    print("OK", name, "->", fname)

# regenerate catalog.md with source and function
from urllib.parse import quote
lines = ["# 精选清单（每 App 一个，Surge 显示 [分类] App名）", "", "| Surge 显示名称 | 来源 | 功能 | 安装链接（本仓库） | 上游链接 |", "|---|---|---|---|---|"]
for i in catalog:
    install = "https://raw.githubusercontent.com/101letters/surge-adblock/main/modules/" + quote(f"{i['category']}-{i['app']}.sgmodule")
    lines.append(f"| [{i['category']}] {i['app']} | {i['source']} | {i.get('desc','去广告')} | {install} | {i['url']} |")
(root / "catalog.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
