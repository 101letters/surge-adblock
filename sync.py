#!/usr/bin/env python3
"""个人使用：拉取上游模块，统一命名/分类后写入 modules/。脚本地址保持指向上游。
catalog 条目可带 "format": "loon"，此时把 Loon 插件转成 Surge 模块
（支持 [Argument] switch 参数转 Surge #!arguments、[Rewrite] header/reject 类、
[Script]/[Rule]/[MitM]；不支持的段落会报错让 Actions 变红，不会静默生成坏模块）。"""
import json, re, sys, urllib.request, pathlib
from urllib.parse import quote

root = pathlib.Path(__file__).parent

def convert_loon(text, item):
    """Loon .plugin -> Surge .sgmodule。
    支持 [Argument] switch 参数（转 #!arguments + argument="k={{{k}}}..."，
    脚本需能解析 k=v 字符串，杏九的脚本可以）、[Rewrite] 的
    header-replace/header-del/reject/reject-dict、[Rule]/[Script]/[MitM]。"""
    sections, current = {}, None
    for raw in text.splitlines():
        line = raw.strip()
        m = re.match(r"^\[(.+)\]$", line)
        if m:
            current = m.group(1).strip().lower()
            sections.setdefault(current, [])
        elif current and line and not line.startswith("#"):
            sections[current].append(line)
    unsupported = [s for s in sections if s not in ("script", "rule", "mitm", "argument", "rewrite")]
    if unsupported:
        raise ValueError(f"不支持转换的段落: {unsupported}")
    # [Argument] key = switch,default,tag=...,desc=...
    args = []
    for line in sections.get("argument", []):
        m = re.match(r"^(\w+)\s*=\s*switch\s*,\s*(true|false)", line)
        if not m:
            raise ValueError(f"不支持的 Argument 行: {line[:80]}")
        args.append((m.group(1), m.group(2)))
    # [Rewrite]
    url_rewrites, header_rewrites, map_local = [], [], []
    for line in sections.get("rewrite", []):
        m = re.match(r"^(\S+)\s+header-replace\s+(\S+)\s+(.+)$", line)
        if m:
            header_rewrites.append(f"http-request {m.group(1)} header-replace {m.group(2)} {m.group(3)}")
            continue
        m = re.match(r"^(\S+)\s+header-del\s+(.+)$", line)
        if m:
            for h in m.group(2).split():
                header_rewrites.append(f"http-request {m.group(1)} header-del {h}")
            continue
        m = re.match(r"^(\S+)\s+(?:-\s+)?reject-dict$", line)
        if m:
            map_local.append(f'{m.group(1)} data-type=text data="{{}}" status-code=200 header="Content-Type: application/json"')
            continue
        m = re.match(r"^(\S+)\s+(?:-\s+)?(reject|reject-200|reject-img)$", line)
        if m:
            url_rewrites.append(f"{m.group(1)} - reject")
            continue
        raise ValueError(f"不支持的 Rewrite 行: {line[:80]}")
    # [Script]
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
        am = re.search(r"argument\s*=\s*\[([^\]]*)\]", rest)
        if am:
            keys = re.findall(r"\{(\w+)\}", am.group(1))
            if not keys:
                raise ValueError(f"无法解析 argument: {e[:80]}")
            kv = "&".join(f"{k}={{{{{{{k}}}}}}}" for k in keys)
            parts.append(f'argument="{kv}"')
        elif "argument" in rest:
            raise ValueError("不支持的 argument 格式")
        parts.append(f"script-path={path}")
        scripts.append(f"{tag} = " + ", ".join(parts))
    if not scripts and not url_rewrites and not map_local and not sections.get("rule"):
        raise ValueError("Loon 插件里没有可转换的内容")
    out = [f"#!name={item['app']} 去广告",
           f"#!category={item['category']}",
           f"#!desc={item.get('desc', '去广告')}（由 Loon 插件自动转换）"]
    if args:
        out.append("#!arguments=" + ",".join(f"{k}:{v}" for k, v in args))
        out.append("#!arguments-desc=true=开启该项隐藏/精简，false=关闭恢复；改完保存生效")
    out.append("")
    if sections.get("rule"):
        out += ["[Rule]"] + sections["rule"] + [""]
    if url_rewrites:
        out += ["[URL Rewrite]"] + url_rewrites + [""]
    if header_rewrites:
        out += ["[Header Rewrite]"] + header_rewrites + [""]
    if map_local:
        out += ["[Map Local]"] + map_local + [""]
    if scripts:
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
    lines += ["", "注：抖音、豆瓣、雪球暂无最新可用的 Surge 模块来源，找到后补入；饿了么由淘宝闪购模块覆盖。"]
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
