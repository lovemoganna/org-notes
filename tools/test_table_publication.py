"""Fail publication if the pinned engine silently drops Org table declarations."""
import html
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

OPS = {"average": "average", "rank": "ranking", "summary": "summary",
       "condition": "condition", "group": "group", "join": "matching"}

HEADER = """#+TITLE: 表格实验兼容性检查
#+WIKI_ID: note-12345678
#+CATEGORY: SQL
#+DATE: 2026-10-04
#+FILETAGS: :sql:
#+SOURCE: 用户提供
#+INGEST_ID: ingest-12345678

* 说明
以下为虚构数据，仅在发布前临时构建。
"""


def check(engine, root):
    note = root / "notes/programming/avg/note-12345678.org"
    note.parent.mkdir(parents=True)
    text = HEADER
    for op in OPS:
        arg = " 60" if op == "condition" else ""
        text += f"\n* {op}\n\n#+MUSEUM_INTERACTIVE: {op}{arg}\n"
        if op in ("group", "join"):
            text += "|键|金额|\n|A|80|\n|B|40|\n"
            if op == "join":
                text += "\n|键|标签|\n|A|甲|\n|A|乙|\n"
        else:
            text += "|成绩|\n|60|\n|60|\n|50|\n"
    note.write_text(text, encoding="utf8")
    (root / "museum.json").write_text("{}")
    shutil.copytree("resources", root / "resources",
                    ignore=shutil.ignore_patterns("org-museum-related-data.js"))
    for args in (["init"], ["add", "notes"], ["-c", "user.name=CI", "-c",
                 "user.email=ci@example.invalid", "commit", "-m", "fixture"]):
        subprocess.run(["git", *args], cwd=root, check=True, stdout=subprocess.DEVNULL)
    site = root / "web"
    subprocess.run([sys.executable, str(engine / "tools/museum_pipeline.py"),
                    "build", "--root", str(root), "--engine", str(engine),
                    "--output", str(site)], check=True, stdout=subprocess.DEVNULL)
    page = (site / "pages/collected/programming/avg/note-12345678.html").read_text("utf8")
    labs = [json.loads(html.unescape(raw)) for raw in re.findall('data-museum-lab="([^"]+)"', page)]
    actual = [(x["unit"], x["kind"]) for x in labs]
    expected = [(f"table-{op}-1", kind) for op, kind in OPS.items()]
    if actual != expected:
        raise RuntimeError(f"Missing or incorrect table experiments: {actual!r} != {expected!r}")
    if "resources/labs/mount.js" not in page or not (site / "resources/labs/general.js").is_file():
        raise RuntimeError("Missing table runtime")
    print("Verified six Org table declarations:", actual)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(sys.argv[1]).resolve(), Path(tmp))
