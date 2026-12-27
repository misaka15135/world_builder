"""Independent, project-local AssetCatalog-1. No WIR writes or network."""

import re
from collections import Counter, defaultdict
from copy import deepcopy
from pathlib import Path

from filelock import FileLock

from .assetlib_branch import VERSION as BRANCH
from .assetlib_branch import subset
from .assetlib_filters import CHANNELS, bounds
from .assetlib_gltf import Model, item
from .assetlib_profile import GRADES, MAP_ALIASES, MAPS, profile
from .assetlib_profile import VERSION as PROFILE
from .assetlib_source import (
    MAX_RECORD,
    checked,
    local_record,
    read_file,
    relative,
    snapshot,
)
from .assetlib_terms import CATEGORIES, VOCABULARY, _index, _labels, category_key, terms
from .assetlib_terms import provider as declared_provider
from .common import (
    AXES,
    UNITS,
    atomic,
    canonical,
    decode,
    digest,
    inside,
    number,
    require,
    uid,
    vector,
)

VERSION = "AssetCatalog-1"
MAX_SELECTION = 4 << 20
TRAITS = {s.split()[0]: s for s in VOCABULARY}


def _maps(names):
    require(
        isinstance(names, (list, tuple))
        and all(isinstance(n, str) and n.casefold() in MAP_ALIASES for n in names),
        "require_maps 使用 " + ", ".join(MAPS),
    )
    return sorted({MAP_ALIASES[n.casefold()] for n in names})


def _contains(term, words, tokens):
    return term in tokens or (not term.isascii() and term in words)


def _active(entry):
    return (
        entry.get("status", "verified") == "verified"
        and entry.get("quarantined", False) is False
    )


def _signature(path):
    s = path.stat()
    return s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns


def _ref(key):
    require(isinstance(key, str) and re.fullmatch("[a-f0-9]{64}", key), "资源引用无效")
    return key


def _tagged(entry):
    """Facet-1 annotations are searchable hints. Source metadata stays immutable."""
    if not (a := entry.get("facets")):
        return entry
    require(
        isinstance(a, dict)
        and a.get("mesh") == entry.get("geometrySHA256")
        and a.get("front") in ("N", "S", "W", "E", "any", "unknown")
        and isinstance(a.get("traits"), list)
        and len(a["traits"]) <= 24,
        "资产特征版本、方向或数量错误",
    )
    menu = TRAITS
    require(
        all(isinstance(t, str) and t in menu for t in a["traits"]), "需要受控特征词"
    )
    tags = [menu[t] for t in a["traits"]]
    return dict(
        entry,
        labels=list(dict.fromkeys(entry["labels"][:1] + tags + entry["labels"][1:])),
        text=entry["text"] + " " + " ".join(tags),
    )


def _public(ref, entry):
    return dict(
        ref=ref,
        origin="external",
        provider=entry.get("provider", "unclassified"),
        license="CC0-1.0",
        category=category_key(entry["category"]) or "其他",
        labels=entry["labels"],
        quality=entry.get("quality", dict(grade="unrated", maps=[])),
        geometrySHA256=entry.get("geometrySHA256"),
        recordSHA256=entry["record"],
        **({"facets": deepcopy(entry["facets"])} if entry.get("facets") else {}),
        **entry["facts"],
    )


def _read_asset(ref, entry, blob):
    require(_active(entry), "资产已隔离")
    raw = read_file(blob(entry["record"]), MAX_RECORD)
    require(digest(raw) == entry["record"], "来源清单损坏")
    hashes = {row["path"]: row["sha256"] for row in decode(raw)["files"]}
    meta, files, actual = checked(
        snapshot, raw, lambda k, n: read_file(blob(hashes[k]), n)
    )
    require(actual == ref, "资产摘要不符")
    model = checked(Model, meta["model"], files)
    require(model.facts == entry["facts"], "资产量测与索引不符")
    require(meta["category"].casefold() == entry["category"], "实物分类与来源清单不符")
    require(
        "provider" not in entry or declared_provider(meta) == entry["provider"],
        "来源地址归类不符",
    )
    if entry.get("profileVersion") == PROFILE:
        measured = profile(model)
        require(
            all(entry.get(k) == v for k, v in measured.items()),
            "几何或贴图等级与索引不符",
        )
        model.profile = measured
    return meta, model, raw


class Catalog:
    def __init__(self, project, *, library=None):
        self.project_id = project.doc["projectId"]
        if library is not None:
            from .assetlib_mount import ReadOnlyLibrary

            require(isinstance(library, ReadOnlyLibrary), "需要可信的本地只读库")
            library._authorize(project)
        self.library = library
        self.root = inside(project.file.root, "library/assetlib-v1")
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = FileLock(str(inside(self.root, ".lock")), timeout=15)
        self._cache = None

    def _state(self, *, readonly=False):
        path = inside(self.root, "catalog.json")
        if not path.exists():
            return dict(
                version=VERSION,
                projectId=self.project_id,
                units=UNITS,
                axes=AXES,
                entries={},
                decisions={},
                instances={},
            )
        token = _signature(path)
        cache = self._cache
        if cache and cache[0] == token:
            return cache[1] if readonly else deepcopy(cache[1])
        state = decode(path.read_bytes())
        require(
            state.pop("checksum") == digest(canonical(state))
            and state["version"] == VERSION
            and state["projectId"] == self.project_id
            and state["axes"] == AXES
            and state["units"] == UNITS,
            "项目索引版本、身份或摘要不符",
        )
        # Regenerate application labels in memory, including indexes from older versions.
        for entry in state["entries"].values():
            if not _active(entry):
                continue
            if "category" not in entry:
                raw = read_file(self._blob(entry["record"]), MAX_RECORD)
                require(digest(raw) == entry["record"], "来源清单损坏")
                entry["category"] = decode(raw)["category"].casefold()
            words = entry["text"].removesuffix(" " + " ".join(entry["labels"]))
            entry["labels"] = _labels(words, entry["category"])
            entry["text"] = words + " " + " ".join(entry["labels"])
        require(_signature(path) == token, "读取期间项目索引已变化，请重试")
        self._cache = (token, state)
        return state if readonly else deepcopy(state)

    def _save(self, state):
        body = dict(state, checksum=digest(canonical(state)))
        atomic(inside(self.root, "catalog.json"), canonical(body))
        self._cache = None

    def _blob(self, key):
        return inside(self.root, "objects/" + _ref(key))

    def _put(self, content):
        key = digest(content)
        path = self._blob(key)
        if not path.exists():
            atomic(path, content, replace=False)
        require(read_file(path, len(content)) == content, "项目原件损坏")
        return key

    def _load(self, ref, state):
        require(_ref(ref) in state["entries"], "资产不在本项目")
        meta, model, _ = _read_asset(ref, state["entries"][ref], self._blob)
        return meta, model

    def _available(self, state):
        rows = state["entries"]
        if self.library is not None:
            rows = self.library._combined(rows)
        return {k: _tagged(v) for k, v in rows.items()}

    def annotate(self, changes):
        """Publish reviewed traits for local entries, keyed by immutable mesh."""
        with self.lock:
            state = self._state()
            for ref, annotation in changes.items():
                row = state["entries"].get(ref)
                require(row and _active(row) and annotation, "未找到可标注的本地实物")
                row["facets"] = deepcopy(annotation)
                _tagged(row)
            self._save(state)

    def _candidate(self, ref, state):
        if self.library is None or ref in state["entries"]:
            return self._load(ref, state)
        meta, model, _ = self.library._read(ref)
        return meta, model

    def _stage(self, path, expected_sha256, expected_ref):
        raw, read = checked(local_record, path)
        require(
            expected_sha256 is None or digest(raw) == expected_sha256,
            "来源清单摘要与选集不符",
        )
        meta, files, ref = checked(snapshot, raw, read)
        require(expected_ref is None or expected_ref == ref, "模型引用与选集不符")
        model = checked(Model, meta["model"], files)
        measurements = profile(model)
        # Only immutable content is staged. No entry is visible before index commit.
        with self.lock:
            for content in files.values():
                self._put(content)
            record = self._put(raw)
        return ref, dict(
            record=record, facts=model.facts, **measurements, **_index(meta)
        )

    def _publish(self, pending):
        with self.lock:
            state = self._state()
            entries = state["entries"]
            duplicates = set()
            changed = False
            for ref, row in pending.items():
                if ref in entries:
                    old = entries[ref]
                    require(_active(old), "禁止重新发布已隔离资产")
                    require(old["record"] == row["record"], "同一模型的来源清单冲突")
                    require(old["facts"] == row["facts"], "已存量测与模型不符")
                    duplicates.add(ref)
                    row = dict(old, **row)
                changed |= entries.get(ref) != row
                entries[ref] = row
            if changed:
                self._save(state)
        return duplicates

    def import_record(self, path, *, expected_sha256=None, expected_ref=None):
        ref, row = self._stage(path, expected_sha256, expected_ref)
        duplicate = ref in self._publish({ref: row})
        return dict(
            ref=ref,
            duplicate=duplicate,
            **{k: row[k] for k in ("record", "facts", "geometrySHA256", "quality")},
        )

    def import_selection(self, root, manifest, sha256):
        """Publish in one index commit, decoding at most one model at a time."""
        base = Path(root).absolute()
        require(
            not base.drive.startswith("\\\\") and base.resolve() == base,
            "需要本地来源目录",
        )
        raw = read_file(inside(base, relative(manifest)), MAX_SELECTION)
        require(digest(raw) == sha256, "选集摘要不符")
        selection = decode(raw)
        require(
            isinstance(selection, dict)
            and _active(selection)
            and selection.get("schema") == "AssetLibrarySelection-1"
            and selection.get("units") == "m"
            and selection.get("axes") == "ENU"
            and isinstance(selection.get("entries"), list)
            and 1 <= len(selection["entries"]) <= 1000,
            "来源选集协议错误",
        )
        plan = {}
        for entry in selection["entries"]:
            require(isinstance(entry, dict) and _active(entry), "选集含隔离或未通过项")
            ref = _ref(entry.get("assetRef"))
            require(ref not in plan, "选集存在重复资产")
            plan[ref] = (
                inside(base, relative(entry.get("path"))),
                _ref(entry.get("sha256")),
            )
        pending = {}
        for ref, (path, sha) in plan.items():
            _, pending[ref] = self._stage(path, sha, ref)
        duplicates = self._publish(pending)
        return dict(
            version=VERSION,
            selectionSHA256=sha256,
            refs=list(plan),
            alreadyPresent=len(duplicates),
        )

    def quarantine(self, ref, reason):
        """Trusted local maintenance only. Never exposed as a model operation."""
        require(
            isinstance(reason, str)
            and reason.isprintable()
            and 0 < len(reason.strip()) <= 500,
            "隔离理由无效",
        )
        with self.lock:
            state = self._state()
            if _ref(ref) not in state["entries"]:
                source = self._available(state).get(ref)
                require(source, "资产不在本项目")
                state["entries"][ref] = dict(record=source["record"])
            state["entries"][ref].update(status="quarantined", quarantineReason=reason)
            self._save(state)

    def reindex(self):
        """Explicit maintenance for legacy projects. Never implied by browsing."""
        state = self._state(readonly=True)
        pending = {}
        for ref, row in state["entries"].items():
            if _active(row):
                meta, model = self._load(ref, state)
                pending[ref] = dict(
                    record=row["record"],
                    facts=model.facts,
                    **(model.profile if hasattr(model, "profile") else profile(model)),
                    **_index(meta),
                )
                del model
        self._publish(pending)
        return self.audit()

    def audit(self):
        state = self._state(readonly=True)
        groups = defaultdict(list)
        quarantined = []
        grades = Counter()
        for ref, row in state["entries"].items():
            if not _active(row):
                quarantined.append(ref)
                continue
            grades[row.get("quality", {}).get("grade", "unrated")] += 1
            if row.get("geometrySHA256"):
                groups[row["geometrySHA256"]].append(ref)
        return dict(
            version=PROFILE,
            units=UNITS,
            axes=AXES,
            originals=sum(grades.values()),
            grades=dict(grades),
            geometryGroups=len(groups),
            quarantined=quarantined,
            repeated={k: sorted(v) for k, v in groups.items() if len(v) > 1},
            derivedVersions=sum(
                r["track"] == "A"
                for history in state["instances"].values()
                for r in history
            ),
        )

    def provenance(self, ref):
        """Local inspector only. Never forward source strings to a model."""
        return self._candidate(ref, self._state(readonly=True))[0]

    def variants(self, ref, *, offset=0):
        """Local revision browser. Keep derived instance versions out of search hits."""
        state = self._state(readonly=True)
        require(
            _ref(ref) in state["entries"] and _active(state["entries"][ref]),
            "原件不存在或已隔离",
        )
        rows = [
            row
            for key, history in sorted(state["instances"].items())
            for row in history
            if row["ref"] == ref and row["track"] == "A"
        ]
        require(
            type(offset) is int and 0 <= offset <= len(rows), "offset 超出改造稿范围"
        )
        return dict(
            version=VERSION,
            units=UNITS,
            axes=AXES,
            original=ref,
            total=len(rows),
            revisions=deepcopy(rows[offset : offset + 24]),
            nextOffset=offset + 24 if offset + 24 < len(rows) else None,
        )

    def _matches(
        self,
        query="",
        *,
        category=None,
        provider=None,
        grade=None,
        max_size_m=None,
        min_size_m=None,
        max_triangles=None,
        require_maps=(),
        geometry=None,
    ):
        require(isinstance(query, str) and len(query) <= 128, "查询过长")
        require(category is None or isinstance(category, str), "类别无效")
        require(
            provider in (None, "polyhaven", "kenney", "other", "unclassified"),
            "provider 取 browse 的来源键名",
        )
        require(
            grade is None or isinstance(grade, str) and grade in (*GRADES, "unrated"),
            "grade 使用 A、B、C 或 unrated",
        )
        issues = []
        low, high = bounds(dict(max_size_m=max_size_m, min_size_m=min_size_m), issues)
        require(not issues, "。".join(issues))
        require(
            max_triangles is None or type(max_triangles) is int and max_triangles >= 0,
            "面数上限错误",
        )
        needed = set(_maps(require_maps))
        if geometry is not None:
            _ref(geometry)
        keywords = terms(query)
        require(not query.strip() or keywords, "查询需要有效中英文词")
        group = category_key(category) if category else None
        entries = self._available(self._state(readonly=True))
        for ref, entry in sorted(entries.items()):
            if not _active(entry):
                continue
            if provider and provider != entry.get("provider", "unclassified"):
                continue
            if (
                category is not None
                and category.casefold() != entry["category"]
                and group != (category_key(entry["category"]) or "其他")
            ):
                continue
            if geometry and entry.get("geometrySHA256") != geometry:
                continue
            quality = entry.get("quality", {})
            if grade and quality.get("grade", "unrated") != grade:
                continue
            if not needed <= set(quality.get("maps", ())):
                continue
            facts = entry["facts"]
            if any(facts["sizeM"]["xyz".index(k)] > v for k, v in high.items()):
                continue
            if any(facts["sizeM"]["xyz".index(k)] < v for k, v in low.items()):
                continue
            if max_triangles is not None and facts["triangles"] > max_triangles:
                continue
            if keywords:
                words = entry["text"]
                tokens = set(words.split())
                if not all(_contains(t, words, tokens) for t in keywords):
                    continue
            yield ref, entry

    def _diagnose(self, query, filters):
        """Partial examples are separate from strict hits and keep every non-text bound."""
        keys = list(dict.fromkeys(terms(query)))
        groups = [
            dict(index=i, term=t, count=0, examples=[]) for i, t in enumerate(keys, 1)
        ]
        eligible = 0
        examples = {}
        for ref, row in self._matches("", **filters):
            eligible += 1
            words = row["text"]
            tokens = set(words.split())
            found = [g for g in groups if _contains(g["term"], words, tokens)]
            for group in found:
                group["count"] += 1
                if len(group["examples"]) < 2 and (
                    ref in examples or len(examples) < 16
                ):
                    examples.setdefault(
                        ref,
                        dict(
                            candidate=_public(ref, row),
                            matches=[g["index"] for g in found],
                        ),
                    )
                    group["examples"].append(ref)
        strict_before = 0
        for g in groups:
            g["beforeFilters"] = 0 if filters else g["count"]
        if filters:
            for _, active in self._matches():
                words = active["text"]
                tokens = set(words.split())
                found = [g for g in groups if _contains(g["term"], words, tokens)]
                strict_before += int(len(found) == len(groups))
                for g in found:
                    g["beforeFilters"] += 1
        unknown = {g["term"] for g in groups if not g["beforeFilters"]}
        for group in groups:
            group["retainedFraction"] = (
                group["count"] / group["beforeFilters"]
                if group["beforeFilters"]
                else None
            )
            group["status"] = (
                "matched"
                if group["count"]
                else "unrecognized"
                if group["term"] in unknown
                else "filtered"
            )
        return dict(
            originalQuery=query,
            strictMatches=0,
            strictBeforeFilters=strict_before,
            eligible=eligible,
            appliedFilters=dict(
                filters, require_maps=_maps(filters.get("require_maps", ()))
            ),
            groups=groups,
            unmatchedTerms=[g["term"] for g in groups if not g["count"]],
            unrecognizedTerms=sorted(unknown),
            partialExamples=deepcopy(list(examples.values())),
        )

    def fixture_hits(self, intents, *, max_triangles):
        """One trusted metadata pass for all storeys. Never match raw provider text."""
        wanted = defaultdict(list)
        hits = {}
        for key, brief in intents.items():
            hits[key] = []
            for category in brief["categories"]:
                wanted[category].append((key, set(brief["query"].split())))
        if not wanted:
            return hits
        for ref, entry in self._matches(max_triangles=max_triangles):
            category = category_key(entry["category"])
            if category not in wanted:
                continue
            labels = {group.split()[0] for group in entry["labels"]}
            for key, required in wanted[category]:
                if required <= labels:
                    hits[key].append(deepcopy(_public(ref, entry)))
        return hits

    def search(self, query="", *, offset=0, limit=None, diagnose=False, **filters):
        """Only return requested metadata. Model bytes are opened by inspect/resolve."""
        require(
            type(offset) is int
            and offset >= 0
            and (limit is None or type(limit) is int and 1 <= limit <= 1000),
            "分页参数错误",
        )
        rows = list(self._matches(query, **filters))
        require(offset <= len(rows), "offset 超出命中范围，请缩小偏移")
        counts = Counter(
            v.get("geometrySHA256") for k, v in rows if v.get("geometrySHA256")
        )
        hits = [
            dict(
                _public(k, v), sameGeometryInResults=counts.get(v.get("geometrySHA256"))
            )
            for k, v in rows[offset : None if limit is None else offset + limit]
        ]
        response = dict(
            version=VERSION,
            units=UNITS,
            axes=AXES,
            total=len(rows),
            offset=offset,
            snapshot=digest(canonical([k for k, _ in rows])),
            hits=deepcopy(hits),
        )
        if diagnose and not rows and query.strip():
            response["diagnosis"] = self._diagnose(query, filters)
        return response

    def coverage(self):
        """A bounded vocabulary of real, active stock. No source names or addresses."""
        from .assetlib_terms import VOCABULARY

        vocabulary = set(VOCABULARY)
        groups = defaultdict(lambda: (Counter(), set()))
        for _, row in self._matches():
            grades, terms = groups[category_key(row["category"]) or "其他"]
            grade = row.get("quality", {}).get("grade")
            grades[grade if grade in GRADES else "unrated"] += 1
            terms.update(s.split()[0] for s in row["labels"] if s in vocabulary)
        return [
            dict(category=k, grades=dict(grades), keywords=sorted(terms)[:40])
            for k, (grades, terms) in sorted(groups.items())[:48]
        ]

    def browse(self, query="", *, offset=0, **filters):
        """Counts reflect the current filter; order is lexical, never a quality rank."""
        categories = Counter()
        providers = Counter()
        labels = Counter()
        grades = Counter()
        groups = set()
        for ref, row in self._matches(query, **filters):
            categories[category_key(row["category"]) or "其他"] += 1
            providers[row.get("provider", "unclassified")] += 1
            labels.update(set(row["labels"][1:]))
            grades[row.get("quality", {}).get("grade", "unrated")] += 1
            if row.get("geometrySHA256"):
                groups.add(row["geometrySHA256"])
        require(type(offset) is int and 0 <= offset <= len(labels), "标签 offset 越界")
        return dict(
            version=PROFILE,
            units=UNITS,
            axes=AXES,
            total=sum(categories.values()),
            categories=[
                dict(category=k, aliases=CATEGORIES[k], count=n)
                for k, n in sorted(categories.items())
            ],
            grades=dict(grades),
            providers=dict(providers),
            gradeBasis=GRADES.copy(),
            mapKeys=list(MAPS),
            mapAliases=MAP_ALIASES.copy(),
            mapCoverage=CHANNELS,
            geometryGroups=len(groups),
            tags=[
                dict(label=k, count=n)
                for k, n in sorted(labels.items())[offset : offset + 32]
            ],
            tagCount=len(labels),
            nextOffset=offset + 32 if offset + 32 < len(labels) else None,
        )

    def inspect(self, refs):
        require(
            isinstance(refs, list)
            and 1 <= len(refs) <= 12
            and len(set(refs)) == len(refs),
            "候选数量或编号错误",
        )
        state = self._state(readonly=True)
        entries = self._available(state)
        for ref in refs:
            self._candidate(ref, state)
        return dict(
            version=VERSION,
            units=UNITS,
            axes=AXES,
            candidates=deepcopy([_public(ref, entries[ref]) for ref in refs]),
        )

    def candidate(self, ref):
        return self._candidate(ref, self._state(readonly=True))[1]

    def live_records(self, refs):
        """Cheap revocation check. Payloads are still verified on every use."""
        entries = self._available(self._state(readonly=True))
        return {
            ref: entries[ref]["record"]
            for ref in refs
            if ref in entries and _active(entries[ref])
        }

    def decide(self, reasons, selected=None):
        """Caller supplies a reason for each candidate, including all rejections."""
        require(
            isinstance(reasons, dict)
            and 1 <= len(reasons) <= 12
            and all(
                isinstance(v, str) and v.isprintable() and 0 < len(v.strip()) <= 500
                for v in reasons.values()
            ),
            "每个候选都须提供理由",
        )
        require(selected is None or selected in reasons, "选择不在候选中")
        reviewed = self.inspect(list(reasons))["candidates"]
        key = uid()
        with self.lock:
            state = self._state()
            entries = self._available(state)
            for candidate in reviewed:
                entry = entries.get(candidate["ref"])
                require(
                    entry
                    and _active(entry)
                    and entry["record"] == candidate["recordSHA256"],
                    "候选已隔离或来源改变",
                )
            choice = dict(selected=selected, reasons=reasons)
            if selected is not None and selected not in state["entries"]:
                choice.update(
                    indexSHA256=self.library.index_sha256,
                    recordSHA256=entries[selected]["record"],
                )
            state["decisions"][key] = choice
            self._save(state)
        return dict(
            decision=key,
            selected=selected,
            rejected=[k for k in reasons if k != selected],
        )

    def reuse(self, decision):
        with self.lock:
            state = self._state()
            require(decision in state["decisions"], "无此决策")
            choice = state["decisions"][decision]
            ref = choice["selected"]
            require(ref is not None, "决策未选用资产")
            if ref not in state["entries"]:
                require(
                    self.library is not None
                    and choice.get("indexSHA256") == self.library.index_sha256,
                    "原件尚未提取，需要挂接原决策对应的只读库",
                )
                meta, model, raw = self.library._read(ref)
                require(digest(raw) == choice["recordSHA256"], "选中来源已变化")
                for content in model.files.values():
                    self._put(content)
                entry = dict(
                    record=self._put(raw),
                    facts=model.facts,
                    **model.profile,
                    **_index(meta),
                    indexSHA256=self.library.index_sha256,
                )
                self.library._check()
                state["entries"][ref] = entry
            else:
                if "recordSHA256" in choice:
                    require(
                        state["entries"][ref]["record"] == choice["recordSHA256"],
                        "本地原件与决策不符",
                    )
                self._load(ref, state)
            row = dict(
                instance=uid(),
                ref=ref,
                decision=decision,
                track="R",
                parent=None,
                scale=[1, 1, 1],
                overrides={},
            )
            return self._append(state, row)

    def _append(self, state, row):
        version = digest(canonical(row))
        state["instances"].setdefault(row["instance"], []).append(
            dict(row, version=version)
        )
        self._save(state)
        return dict(row, version=version)

    def branch_nodes(self, instance, base, *, measurement, reason):
        """Fork an explicit inspected selection, retaining the whole source instance."""
        require(
            isinstance(reason, str)
            and reason.isprintable()
            and 0 < len(reason.strip()) <= 500,
            "分支需要单行理由",
        )
        proof = deepcopy(measurement)
        require(isinstance(proof, dict) and "selection" in proof, "需要量测凭据")
        token = proof.pop("selection")
        require(
            token == digest(canonical(proof))
            and proof.get("version") == "SourceNodes-1",
            "源选区量测已变化",
        )
        with self.lock:
            state = self._state()
            original = self._revision(state, instance, None)
            require(
                original["version"] == base and original["track"] == "R",
                "须从当前未修改的整件实例分支",
            )
            ref = original["ref"]
            require(
                proof.get("parentRef") == ref
                and state["entries"][ref]["record"] == proof.get("recordSHA256"),
                "选区与已复用来源不符",
            )
            meta, source = self._load(ref, state)
            spec = dict(
                version=BRANCH,
                selection=token,
                reasonSHA256=digest(reason.encode()),
                **{
                    k: proof[k]
                    for k in (
                        "parentRef",
                        "recordSHA256",
                        "gltfSHA256",
                        "scope",
                        "paths",
                        "slots",
                    )
                },
            )
            row = dict(
                original,
                instance=uid(),
                track="A",
                parent=None,
                forkOf=dict(instance=instance, version=base),
                nodeSelection=spec,
            )
            row.pop("version")
            model = self._derive(row, meta, source)
            require(
                model.facts["triangles"] == proof["triangles"]
                and model.facts["sizeM"] == proof["sizeM"],
                "分支与源选区量测不一致",
            )
            return self._append(state, row)

    def revise(
        self, instance, base, *, size_m=None, uniform=None, material=None, fork=False
    ):
        """Absolute target extents (ENU) around the original pivot; linear PBR factors."""
        with self.lock:
            state = self._state()
            row = self._revision(state, instance, base if fork else None)
            require(base == row["version"], "实例版本已过期")
            meta, source = self._load(row["ref"], state)
            facts = state["entries"][row["ref"]]["facts"]
            if selection := row.get("nodeSelection"):
                facts = checked(subset, source, meta["model"], selection).facts
            before = deepcopy(row)
            if uniform is not None:
                require(
                    size_m is None
                    and isinstance(uniform, dict)
                    and uniform.keys() == {"axis", "target_m"}
                    and uniform["axis"] in ("X", "Y", "Z")
                    and number(uniform["target_m"], 1e-6, 1e5),
                    "uniform 须指定 axis 为 X/Y/Z 和正数 target_m，不能同时传 size_m",
                )
                length = facts["sizeM"]["XYZ".index(uniform["axis"])]
                require(length > 0, "uniform.axis 的原始尺寸为零")
                factor = uniform["target_m"] / length
                require(number(factor, 1e-5, 1e5), "uniform.target_m 所需缩放超限")
                row.update(scale=[factor] * 3, uniform=uniform)
            if size_m is not None:
                require(
                    vector(size_m, 3, 1e-6, 1e5) and min(facts["sizeM"]) > 0,
                    "size_m 须为三轴正数，且原始各轴跨度均须为正",
                )
                scale = [t / s for t, s in zip(size_m, facts["sizeM"])]
                require(vector(scale, 3, 1e-5, 1e5), "实例缩放超限")
                row["scale"] = scale
                row.pop("uniform", None)
            edits = (
                []
                if material is None
                else material
                if isinstance(material, list)
                else [material]
            )
            require(
                material is None or 1 <= len(edits) <= 24,
                "材质修订需要一至二十四个不同槽位",
            )
            touched = set()
            for change in edits:
                require(
                    isinstance(change, dict)
                    and type(change.get("slot")) is int
                    and len(change) > 1,
                    "材质项需要整数 slot 及材质参数",
                )
                slot = change["slot"]
                require(slot not in touched, "每个材质槽只能出现一次")
                touched.add(slot)
                if selection:
                    require(slot in selection["slots"], "该材质槽未绑定选区")
                original = item(facts["materials"], slot)
                patch = row["overrides"].setdefault(str(slot), {})
                for k, v in change.items():
                    if k == "slot":
                        continue
                    require(
                        (k == "baseColorFactor" and vector(v, 4, 0, 1))
                        or (
                            k in {"metallicFactor", "roughnessFactor"}
                            and number(v, 0, 1)
                        ),
                        "不支持的材质参数",
                    )
                    if v == original[k]:
                        patch.pop(k, None)
                    else:
                        patch[k] = v
                if not patch:
                    del row["overrides"][str(slot)]
            require(
                row["scale"] != before["scale"]
                or row["overrides"] != before["overrides"],
                "没有实际修改",
            )
            row.pop("version")
            row.pop("restoredFrom", None)
            edited = dict(row, parent=base, track="A")
            if fork:
                edited.update(
                    instance=uid(),
                    parent=None,
                    forkOf=dict(instance=instance, version=base),
                )
            self._derive(edited, meta, source)
            return self._append(state, edited)

    def undo(self, instance, base, *, fork=False):
        """Append a measured restoration. Never rewind or mutate a saved revision."""
        with self.lock:
            state = self._state()
            current = self._revision(state, instance, base if fork else None)
            require(current["version"] == base, "实例版本已过期")
            at = current
            seen = set()
            while at.get("restoredFrom"):
                require(at["version"] not in seen, "撤销记录循环")
                seen.add(at["version"])
                ptr = at["restoredFrom"]
                at = self._revision(state, ptr["instance"], ptr["version"])
                require(
                    at["ref"] == current["ref"]
                    and at["decision"] == current["decision"],
                    "撤销记录越界",
                )
            ptr = (
                dict(instance=at["instance"], version=at["parent"])
                if at["parent"]
                else at.get("forkOf")
            )
            require(ptr, "已到首次复用，不能继续撤销")
            previous = self._revision(state, ptr["instance"], ptr["version"])
            require(
                previous["ref"] == current["ref"]
                and previous["decision"] == current["decision"],
                "撤销记录越界",
            )
            meta, source = self._load(current["ref"], state)
            restored = dict(
                current,
                track="A",
                parent=base,
                restoredFrom=ptr,
                scale=previous["scale"],
                overrides=previous["overrides"],
            )
            restored.pop("version")
            for key in ("uniform", "nodeSelection"):
                restored.pop(key, None)
                if key in previous:
                    restored[key] = previous[key]
            if fork:
                restored.update(
                    instance=uid(),
                    parent=None,
                    forkOf=dict(instance=instance, version=base),
                )
            actual = self._derive(restored, meta, source)
            prior = self._derive(previous, meta, source)
            require(
                actual.facts == prior.facts and actual.files == prior.files,
                "撤销后网格、材质或贴图不符",
            )
            return self._append(state, restored)

    @staticmethod
    def _revision(state, instance, version):
        require(instance in state["instances"], "未知实例")
        history = state["instances"][instance]
        parent = None
        for row in history:
            value = {k: v for k, v in row.items() if k != "version"}
            require(
                row["instance"] == instance
                and row["parent"] == parent
                and digest(canonical(value)) == row["version"],
                "实例修订链损坏",
            )
            if "nodeSelection" in row:
                spec = row["nodeSelection"]
                require(
                    isinstance(spec, dict)
                    and spec.get("parentRef") == row["ref"]
                    and spec.get("recordSHA256")
                    == state["entries"][row["ref"]]["record"],
                    "节点分支与项目来源版本不符",
                )
            parent = row["version"]
            if version == parent:
                return deepcopy(row)
        require(version is None, "未知实例版本")
        return deepcopy(history[-1])

    def resolve(self, instance, version=None):
        state = self._state(readonly=True)
        row = self._revision(state, instance, version)
        meta, source = self._load(row["ref"], state)
        return row, meta, self._derive(row, meta, source)

    @staticmethod
    def _derive(row, meta, source):
        if selection := row.get("nodeSelection"):
            require(
                row["track"] == "A" and selection["parentRef"] == row["ref"],
                "分支来源不符",
            )
            source = checked(subset, source, meta["model"], selection)
        if row["track"] == "R" or (row["scale"] == [1, 1, 1] and not row["overrides"]):
            source.scale_check = check_dimensions(row, source.facts, source.facts)
            return source
        doc = deepcopy(source.doc)
        for slot, changes in row["overrides"].items():
            mat = item(doc["materials"], int(slot))
            mat.setdefault("pbrMetallicRoughness", {}).update(changes)
        if row["scale"] != [1, 1, 1]:
            x, y, z = row["scale"]
            scene = doc["scenes"][0]
            parent = dict(children=scene["nodes"], scale=[x, z, y])
            scene["nodes"] = [len(doc["nodes"])]
            doc["nodes"].append(parent)
        files = source.files.copy()
        files[meta["model"]] = canonical(doc)
        model = checked(Model, meta["model"], files)
        model.scale_check = check_dimensions(row, source.facts, model.facts)
        return model

    def observe(self, instance, version=None):
        row, _, model = self.resolve(instance, version)
        return dict(
            version=VERSION,
            units=UNITS,
            axes=AXES,
            revision=row,
            facts=model.facts,
            scaleCheck=model.scale_check,
        )


def check_dimensions(row, source, actual):
    """Compare remeasured mesh extents with the immutable source and explicit request."""
    ratios = []
    for original, length, scale in zip(source["sizeM"], actual["sizeM"], row["scale"]):
        require(
            abs(length - original * scale) <= max(1e-9, length * 1e-9),
            "实测与修订缩放不一致",
        )
        ratios.append(length / original if original else None)
    measured = [v for v in ratios if v is not None]
    require(measured and min(measured) > 0, "无法复测有效缩放")
    spread = max(measured) / min(measured) - 1
    result = dict(
        measuredScale=ratios,
        relativeSpread=spread,
        uniformWithinTolerance=spread <= 1e-9 and len(set(row["scale"])) == 1,
    )
    if lock := row.get("uniform"):
        delta = abs(actual["sizeM"]["XYZ".index(lock["axis"])] - lock["target_m"])
        require(
            result["uniformWithinTolerance"] and delta <= 1e-9,
            "锁比例或目标尺寸复验失败",
        )
        result.update(lock=lock, absoluteErrorM=delta)
    return result
