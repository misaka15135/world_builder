"""Manage the current project's evidence, citations and skill availability."""

from copy import deepcopy

from ..common import require
from ..library import WebSearch
from .projects import ProjectSession


class KnowledgeService:
    def __init__(self, projects: ProjectSession):
        self.projects = projects

    def list_items(self):
        lib = self.projects.catalog()
        skills = deepcopy(lib.data["skills"])
        for skill in skills.values():
            for ref in skill["sources"].values():
                ref["available"] = ref["id"] in lib.chunks if "url" not in ref else None
        return dict(
            sources=list(lib.data["sources"]), assets=lib.data["assets"], skills=skills
        )

    def import_text(self, share):
        lib = self.projects.catalog()
        file = self.projects.picker.document(source=True)
        if file:
            require(
                file.suffix.lower() in (".txt", ".md")
                and file.stat().st_size <= 4_000_000,
                "请选择不超过 4 MB 的文本",
            )
            lib.source(file.name, file.read_text(encoding="utf-8-sig"), share)

    def remove(self, title):
        return self.projects.catalog().source(title)

    def search(self, query):
        lib = self.projects.catalog()
        return lib.search(query, WebSearch(lambda: lib.data["web"]))

    def toggle(self, id):
        lib = self.projects.catalog()
        item = deepcopy(lib.data["skills"][id])
        item["enabled"] = not item["enabled"]
        return lib.record("skills", item)

    def allow_web(self, value):
        lib = self.projects.catalog()
        lib.data["web"] = value
        lib.save()
