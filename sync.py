#!/usr/bin/env python3
"""个人使用：拉取上游模块，统一命名/分类后写入 modules/。脚本地址保持指向上游。
catalog 条目可带 "format": "loon"，此时把 Loon 插件转成 Surge 模块
（仅支持无开关参数的 [Script]/[Rule]/[MitM] 型插件，如杏九的麦当劳/星巴克/海底捞；
带 [Argument]/[Rewrite] 的会报错并让 Actions 变红，不会静默生成坏模块）。"""
import json, re, sys, urllib.request, pathlib
from urllib.parse import quote

root = pathlib.Path(__file__).parent

def convert_loon(text, item):
    """Loon .plugin -> Surge .sgmodule（无 argument 的脚本型插件）。"""
    sections, current = {}, None
    for raw in text.splitlines():
        line = raw.strip()
        m = re.match(r"^\[(.+)\]$", line)
        if m:
            current = m.group(1).strip().lower()
            sections.setdefault(current, [])
        elif current and line and not line.startswith("#"):
            sections[current].append(line)
    unsupported = [s for s in sections if s not in ("script", "rule", "mitm")]
    if unsupported:
        raise ValueError(f"不支持转换的段落: {unsupported}")
    # [Script] 行可能折行：以 http-request/http-response 开头为新条目，其余拼到上一条
    entries = []
    for line in sections.get("script", []):
        if re.match(r"^http-(request|response)\s", line):
            entries.append(line)
        elif entries:
            entries[-1] += " " + line
    scripts = []
    for e in entries:
        m = re.match(r"^(http-(?:request|response))\s+(\S+)\s+(.*)$", e)
        if not m:
            raise ValueError(f"无法解析 Script 行: {e[:80]}")
        typ, pattern, rest = m.groups()
        if "argument" in rest:
            raise ValueError("带 argument 开关的插件暂不支持自动转换")
        def param(key):
            mm = re.search(rf"{key}\s*=\s*([^,]+)", rest)
            return mm.group(1).strip() if mm else None
        path = param("script-path")
        if not path:
            raise ValueError(f"Script 行缺 script-path: {e[:80]}")
        tag = param("tag") or f"{item['app']}去广告"
        parts = [f"type={typ}", f"pattern={pattern}"]
        if (param("requires-body") or "").lower() == "true":
            parts.append("requires-body=1")
        bb = param("binary-body-mode")
        if bb is not None:
            parts.append(f"binary-body-mode={1 if bb.lower() == 'true' else 0}")
        if param("timeout"):
            parts.append(f"timeout={param('timeout')}")
        parts.append(f"script-path={path}")
        scripts.append(f"{tag} = " + ", ".join(parts))
    if not scripts:
        raise ValueError("Loon 插件里没有可转换的 Script")
    out = [f"#!name={item['app']} 去广告",
           f"#!category={item['category']}",
           f"#!desc={item.get('desc', '去广告')}（由 Loon 插件自动转换）", ""]
    if sections.get("rule"):
        out += ["[Rule]"] + sections["rule"] + [""]
    out += ["[Script]"] + scripts + [""]
    hosts = []
    for line in sections.get("mitm", []):
        m = re.match(r"^hostname\s*=\s*(.+)$", line)
        if m:
            hosts.append(m.group(1).strip())
    if hosts:
        out += ["[MITM]", "hostname = %APPEND% " + ", ".join(hosts), ""]
    return "\n".join(out)

def main():
    out = root / "modules"; out.mkdir(exist_ok=True)
    keep = {f"{i['slug']}.sgmodule" for i in json.loads((root / "catalog.json").read_text(encoding="utf-8"))}
    for old in out.glob("*.sgmodule"):
        if old.name not in keep:
            old.unlink()
    catalog = json.loads((root / "catalog.json").read_text(encoding="utf-8"))
    failures = []
    for item in catalog:
        name = f"{item['app']} 去广告"
        try:
            text = urllib.request.urlopen(item["url"], timeout=30).read().decode("utf-8", "ignore")
            if item.get("format") == "loon":
                text = convert_loon(text, item)
        except Exception as e:
            print("FAIL", name, e); failures.append(name); continue
        if item.get("format") != "loon":
            if re.search(r"^#!name=", text, re.M):
                text = re.sub(r"^#!name=.*$", f"#!name={name}", text, count=1, flags=re.M)
            else:
                text = f"#!name={name}\n" + text
            if re.search(r"^#!category=", text, re.M):
                text = re.sub(r"^#!category=.*$", f"#!category={item['category']}", text, count=1, flags=re.M)
            else:
                text = text.replace(f"#!name={name}", f"#!name={name}\n#!category={item['category']}", 1)
        fname = f"{item['slug']}.sgmodule"
        (out / fname).write_text(text, encoding="utf-8")
        print("OK", name, "->", fname)

    lines = ["# 精选清单（每 App 一个，Surge 显示 [分类] App名）", "",
             "| Surge 显示名称 | 来源 | 功能 | 安装链接（本仓库） | 上游链接 |", "|---|---|---|---|---|"]
    for i in catalog:
        install = "https://raw.githubusercontent.com/101letters/surge-adblock/main/modules/" + i["slug"] + ".sgmodule"
        lines.append(f"| {i['app']} 去广告 | {i['source']} | {i.get('desc','去广告')} | {install} | {i['url']} |")
    lines += ["", "注：天猫、抖音、大众点评、饿了么、豆瓣、雪球暂无可用的 Surge 模块来源（天猫/大众点评的 Loon 版带开关参数，自动转换暂不支持），找到后补入。"]
    (root / "catalog.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


    # 生成一键安装页 index.html（GitHub Pages）
    import html as _html
    from urllib.parse import quote as _q
    _g = {}
    for i in catalog:
        _g.setdefault(i['category'], []).append(i)
    _out = ['<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Surge 去广告一键安装</title><style>body{font-family:-apple-system,sans-serif;margin:16px}h2{margin:24px 0 8px}a{display:inline-block;margin:4px;padding:8px 12px;border:1px solid #ccc;border-radius:8px;text-decoration:none;color:#06c}</style></head><body><h1>Surge 去广告一键安装</h1><p>点按钮跳转 Surge 安装</p>']
    for _cat, _its in _g.items():
        _out.append(f"<h2>{_html.escape(_cat)}</h2>")
        for i in _its:
            _raw = f"https://raw.githubusercontent.com/101letters/surge-adblock/main/modules/{i['slug']}.sgmodule"
            _out.append(f'<a href="surge:///install-module?url={_q(_raw, safe="")}">{_html.escape(i["app"])} 去广告</a>')
    _out.append('</body></html>')
    (root / "index.html").write_text("\n".join(_out), encoding="utf-8")

    if failures:
        print(f"\n{len(failures)} 个上游同步失败: {', '.join(failures)}")
        sys.exit(1)

if __name__ == "__main__":
    main()
