"""Manage a workspace's evidence, citations and skill availability."""

import ntpath
from copy import deepcopy

from ..common import Invalid, require
from ..library import WebSearch, check_skill, check_trial
from .projects import ProjectSession


class KnowledgeService:
    def __init__(self, projects: ProjectSession):
        self.projects = projects

    def list_items(self):
        lib = self.projects.catalog()
        with lib.lock:
            skills = deepcopy(lib.data["skills"])
            for skill in skills.values():
                for ref in skill["sources"].values():
                    if "url" in ref:
                        ref["available"] = None
                    else:
                        chunk = lib.chunks.get(ref["id"])
                        ref["available"] = bool(chunk)
                        ref["share"] = bool(chunk and chunk["share"])
                        if not chunk:
                            ref.pop("text", None)
                self._check_availability(lib, skill)
            return dict(
                sources=list(lib.data["sources"]),
                assets=deepcopy(lib.data["assets"]),
                skills=skills,
            )

    @staticmethod
    def _check_availability(lib, skill):
        reason = ""
        try:
            check_skill(lib, skill)
        except (Invalid, KeyError, TypeError) as exc:
            reason = str(exc) if isinstance(exc, Invalid) else "资料依据不可用"
        for key, receipt in skill["verified"].items():
            try:
                check_trial(lib, key, receipt)
                receipt["unavailableReason"] = reason
            except (ValueError, KeyError, TypeError) as exc:
                receipt["unavailableReason"] = str(exc) or "样件不可用"
            receipt["available"] = not receipt["unavailableReason"]
        skill["available"] = skill["enabled"] and any(
            row["available"] for row in skill["verified"].values()
        )

    def import_utf8(self, title, text, share):
        """Import a bounded text value. The display name is never a file path."""
        is_reserved = getattr(
            ntpath,
            "isreserved",
            lambda p: ntpath.splitext(p)[0].upper()
            in {
                "CON",
                "PRN",
                "AUX",
                "NUL",
                *(f"COM{i}" for i in range(1, 10)),
                *(f"LPT{i}" for i in range(1, 10)),
            },
        )
        require(
            isinstance(title, str)
            and 1 <= len(title) <= 255
            and title == title.strip()
            and title.isprintable()
            and ntpath.basename(title) == title
            and not is_reserved(title)
            and ntpath.splitext(title)[1].lower() in (".txt", ".md"),
            "请提供不含路径的 .txt 或 .md 文件名",
        )
        require(type(share) is bool, "请确认是否允许发送资料")
        require(isinstance(text, str) and "\0" not in text, "请选择 UTF-8 文本")
        try:
            size = len(text.encode("utf-8"))
        except UnicodeEncodeError:
            raise Invalid("请选择 UTF-8 文本") from None
        require(size <= 4_000_000, "资料超过 4 MB")
        self.projects.catalog().source(title, text.removeprefix("\ufeff"), share)

    def import_text(self, share):
        self.projects.catalog()
        file = self.projects.picker.document(source=True)
        if file:
            require(
                file.suffix.lower() in (".txt", ".md")
                and file.stat().st_size <= 4_000_000,
                "请选择不超过 4 MB 的文本",
            )
            try:
                text = file.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError as exc:
                raise Invalid("请选择 UTF-8 编码的文本文件") from exc
            confirm = getattr(self.projects.picker, "confirm_source", None)
            if confirm:
                share = confirm(file.name, text, share)
                if share is None:
                    return
            self.import_utf8(file.name, text, share)

    def remove(self, title):
        return self.projects.catalog().source(title)

    def search(self, query):
        lib = self.projects.catalog()
        return lib.search(query, WebSearch(lambda: lib.data["web"]))

    def toggle(self, id):
        lib = self.projects.catalog()
        with lib.lock:
            require(id in lib.data["skills"], "找不到技能")
            item = deepcopy(lib.data["skills"][id])
            if not item["enabled"]:
                check_skill(lib, item)
                status = deepcopy(item)
                self._check_availability(lib, status)
                require(
                    any(t["available"] for t in status["verified"].values()),
                    "没有可核实的试样，请先恢复样件和依据",
                )
            item["enabled"] = not item["enabled"]
            return lib.record("skills", item)

    def allow_web(self, value):
        require(type(value) is bool, "请确认是否允许网页检索")
        self.projects.catalog().allow_web(value)
