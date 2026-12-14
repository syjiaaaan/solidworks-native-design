"""Compare the CAD documents in a saved check report with disk. No COM or writes."""
import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path


def records(report):
    """Return (path, sha256) pairs. Reject ambiguous key-to-path mappings."""
    if isinstance(report.get("documents"), list):
        docs = report["documents"]
        if report.get("document_count", len(docs)) != len(docs):
            raise ValueError("document_count 与 documents 数量不一致")
        return [(doc["path"], doc["sha256"]) for doc in docs]

    by_key = {}
    components = report["components"]
    for item in components.values():
        key, path = item["key"], item["path"]
        if by_key.setdefault(key, path) != path:
            raise ValueError(f"同一文档键指向不同路径 {key}")
    features = report["features"]
    remaining = set(features) - set(by_key)
    if len(remaining) != 1 or not set(by_key).issubset(features):
        raise ValueError("不能唯一对应总装与引用文档，检查 features 和 components")
    by_key[remaining.pop()] = report["assembly"]
    if report["document_count"] != len(by_key):
        raise ValueError("document_count 与文档键数量不一致")
    if len(components) != report["leaf_count"] + report["subassembly_instances"]:
        raise ValueError("组件数与零件及子装配实例数之和不一致")
    if "counts" in report and Counter(x["key"] for x in components.values()) != report["counts"]:
        raise ValueError("实例分项统计与组件记录不一致")
    return [(path, features[key]["sha256"]) for key, path in by_key.items()]


def snapshot(root, report):
    if not root.is_dir():
        raise ValueError("工程目录不存在")
    files = {}
    for name, expected in records(report):
        if not isinstance(name, str) or not name.strip():
            raise ValueError("文档路径为空")
        p = Path(name.replace("\\", "/"))
        if p.drive and not p.is_absolute() or str(p).startswith(("\\\\", "//")):
            raise ValueError(f"不支持网络路径或盘符相对路径 {name}")
        p = (root / p).resolve()
        if root not in p.parents or p.suffix.lower() not in (".sldprt", ".sldasm", ".slddrw"):
            raise ValueError(f"路径超出工程目录或不是原生文档 {name}")
        if p in files or not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
            raise ValueError(f"文档重复或哈希格式不完整 {name}")
        files[p] = expected.lower()
    if not files:
        raise ValueError("没有可核对的文档")

    differences = []
    for p, expected in files.items():
        h = hashlib.sha256()
        try:
            with p.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    h.update(block)
            if h.hexdigest() == expected and p.stat().st_size > 0:
                continue
            reason = "changed_or_empty"
        except FileNotFoundError:
            reason = "missing"
        except OSError as exc:
            reason = f"unreadable ({exc})"
        differences.append({"path": str(p.relative_to(root)), "reason": reason})

    return {
        "scope": "仅比较报告列出的磁盘文档。未检查打开的文档、建模参数、当前配置或原生几何。",
        "listed": len(files), "matched": len(files) - len(differences),
        "differences": differences,
        "reported_passed": report.get("passed"),
        "reported_rebuild": report.get("rebuild"),
        "reported_scope": report.get("scope"),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="工程根目录")
    parser.add_argument("report", type=Path, help="相对工程根目录的 JSON 报告路径，或完整路径")
    args = parser.parse_args()
    try:
        root = args.root.resolve()
        report = json.loads((root / args.report).read_text(encoding="utf-8-sig"))
        result = snapshot(root, report)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError) as exc:
        print(json.dumps({"error": str(exc), "status": "unverified"}, ensure_ascii=False))
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return int(bool(result["differences"]))


if __name__ == "__main__":
    raise SystemExit(main())
