#!/usr/bin/env python3
"""从 Maven 日志里找出没拉下来的构件，用 curl 补进本地仓库。

阿里云镜像对 Java TLS 会随机断开。构建改走华为云之后，若仍有个别失败，
这个脚本按日志里的坐标把 jar/pom 和校验文件补上，并删掉 .lastUpdated，
让下一轮 mvn 直接用本地文件。
"""
import os
import re
import subprocess
import sys
from pathlib import Path

MIRRORS = (
    "https://maven.aliyun.com/repository/public",
    "https://repo.huaweicloud.com/repository/maven",
)
REPO = Path.home() / ".m2" / "repository"
# g:a:packaging:version 或 g:a:packaging:classifier:version（sources 是 classifier）
COORD = re.compile(
    r"(?:Could not transfer artifact|could not be resolved:)\s*"
    r"([A-Za-z0-9_.\-]+):([A-Za-z0-9_.\-]+):(jar|pom|war|zip):(?:([A-Za-z0-9_.\-]+):)?([A-Za-z0-9_.\-]+)"
)


def coords(text: str):
    found = []
    seen = set()
    for m in COORD.finditer(text):
        group, artifact, packaging, classifier, version = m.groups()
        # 版本号本身含有数字和点；classifier 只有 sources/javadoc 这类词。
        # 正则把「没有 classifier」的版本误吞进 classifier 时，这里没有这种情况：
        # 可选组要求后面还有一个冒号。
        key = (group, artifact, packaging, classifier or "", version)
        if key not in seen:
            seen.add(key)
            found.append(key)
    return found


def dest_for(group, artifact, version, ext):
    path = REPO.joinpath(*group.split("."), artifact, version)
    path.mkdir(parents=True, exist_ok=True)
    name = f"{artifact}-{version}.{ext}"
    return path, name


def curl(url: str, dest: Path) -> bool:
    proc = subprocess.run(
        ["curl", "-fL", "--retry", "3", "--max-time", "90", "-o", str(dest), url],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0 or not dest.exists() or dest.stat().st_size == 0:
        dest.unlink(missing_ok=True)
        return False
    return True


def fill_one(group, artifact, packaging, classifier, version) -> bool:
    suffix = f"-{classifier}" if classifier else ""
    base_name = f"{artifact}-{version}{suffix}"
    exts = [packaging, f"{packaging}.sha1"]
    ok_any = False
    folder = None
    for ext in exts:
        folder, _name = dest_for(group, artifact, version, packaging)
        filename = f"{base_name}.{ext}"
        target = folder / filename
        rel = "/".join([*group.split("."), artifact, version, filename])
        if target.exists() and target.stat().st_size > 0 and ext == packaging:
            print(f"have {rel}")
            ok_any = True
            continue
        got = False
        for mirror in MIRRORS:
            url = f"{mirror}/{rel}"
            print(f"get  {url}")
            if curl(url, target):
                print(f"ok   {target} ({target.stat().st_size} bytes)")
                ok_any = True
                got = True
                break
        if not got:
            print(f"miss {rel}")
    if folder is not None:
        for marker in folder.glob("*.lastUpdated"):
            marker.unlink()
            print(f"drop {marker.name}")
        remote = folder / "_remote.repositories"
        line = f"{base_name}.{packaging}>aliyun-public=\n"
        old = remote.read_text() if remote.exists() else (
            "#NOTE: This is a Maven Resolver internal implementation file, its format can be changed without prior notice.\n"
        )
        if line not in old:
            remote.write_text(old + line)
    return ok_any


def main():
    log = Path(sys.argv[1]).read_text(errors="replace")
    items = coords(log)
    if not items:
        print("NO_COORD")
        return 2
    filled = 0
    for group, artifact, packaging, classifier, version in items:
        label = f"{group}:{artifact}:{packaging}:{version}"
        if classifier:
            label = f"{group}:{artifact}:{packaging}:{classifier}:{version}"
        print(f"coord {label}")
        if fill_one(group, artifact, packaging, classifier, version):
            filled += 1
        # 日志里经常先报 pom 握手失败。只补 pom 的话，下一轮拉 jar 还会断一次。
        if packaging == "pom" and not classifier:
            print(f"coord {group}:{artifact}:jar:{version}")
            if fill_one(group, artifact, "jar", None, version):
                filled += 1
    print(f"FILLED {filled}/{len(items)}")
    return 0 if filled else 3


if __name__ == "__main__":
    raise SystemExit(main())
