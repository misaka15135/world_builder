"""Local proposal recovery. Only reuse checked replies, never approvals or WIR writes."""

from copy import deepcopy
from threading import Lock
from time import sleep

from . import VERSION
from .common import atomic, canonical, decode, digest, inside, require


class Checkpoint:
    def __init__(self, run, text):
        self.run = run
        self.lock = Lock()
        self.old = {}
        self.rows = {}
        self.stage_snapshots = {}
        self.unsaved = False
        identity = [VERSION, run.base, getattr(run.model, "host", None), run.model.model, text]
        self.key = digest(canonical(identity))
        self.path = inside(run.resume_home, self.key + ".json")
        if not self.path.is_file():
            return
        try:
            require(self.path.stat().st_size <= 16_000_000, "恢复文件超限")
            data = decode(self.path.read_bytes())
            require(isinstance(data, dict), "恢复文件无效")
            if data.get("key") != self.key:
                return
            rows, seed = data["rows"], data["seed"]
            require(
                isinstance(rows, dict)
                and type(seed) is int
                and 0 <= seed < 2**48
                and data["digest"] == digest(canonical([self.key, seed, rows])),
                "恢复文件损坏",
            )
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            OverflowError,
            RecursionError,
        ):
            run.warnings.append("本机进度损坏或无法读取，已跳过")
            return
        if (
            rows
            and run.alternative(
                "发现上次未完成的构建",
                f"同一项目、版本和需求有 {len(rows)} 条通过校验的提案。恢复时重新核对方案和几何，缺失步骤和最终复核仍会调用模型。",
                {"resume": "恢复已验证的提案", "fresh": "放弃上次进度，重新规划"},
            )
            == "resume"
        ):
            run.site_seed = seed
            self.old = rows.copy()
            self.rows = rows
        elif rows:
            self.clear()

    def identity(self, role, action, guide, ctx, task):
        brief = [task.goal, sorted(task.scope), task.layout] if task else None
        inputs = [role, action, guide, ctx, brief, self.run.intent]
        if self.run.approved_changes:
            inputs.append(self.run.approved_changes)
        return digest(canonical(inputs))

    def take(self, key):
        with self.lock:
            return self.old.pop(key, None)

    def save(self, key, reply):
        event = None
        with self.lock:
            previous = self.rows.copy()
            self.rows[key] = deepcopy(reply)
            try:
                seed = self.run.site_seed
                checksum = digest(canonical([self.key, seed, self.rows]))
                raw = canonical(
                    dict(key=self.key, seed=seed, rows=self.rows, digest=checksum)
                )
                require(len(raw) <= 16_000_000, "恢复文件超限")
                try:
                    atomic(self.path, raw)
                except PermissionError:
                    # A short-lived file lock can prevent replacement on Windows.
                    sleep(0.05)
                    atomic(self.path, raw)
                    event = "checkpoint_retry_saved", {}
            except (ValueError, TypeError, OverflowError, RecursionError) as exc:
                # Do not let one invalid or oversized row poison later snapshots.
                self.rows = previous
                event = "checkpoint_skipped", dict(error=type(exc).__name__)
                note = "有提案无法写入断点，恢复时将重新核对，本次生成不受影响"
                if note not in self.run.warnings:
                    self.run.warnings.append(note)
            except OSError as exc:
                # Keep checked rows in memory. Next save writes a complete snapshot.
                event = (
                    "checkpoint_deferred",
                    dict(error=type(exc).__name__, code=exc.errno),
                )
                if not self.unsaved:
                    self.run.warnings.append(
                        "本机断点暂未写入，下次保存将补写，本次生成不受影响"
                    )
                self.unsaved = True
            else:
                if self.unsaved:
                    event = "checkpoint_caught_up", dict(rows=len(self.rows))
                    self.unsaved = False
        if event:
            self.run.log(event[0], **event[1])

    def save_stage_snapshot(self, stage, payload, locked_ids=None):
        with self.lock:
            snap = self.run.resilience.save_snapshot(stage, payload, locked_ids)
            self.stage_snapshots[stage] = snap.meta()
            self.run.log("stage_snapshot", **snap.meta())
            return snap

    def rollback_stage(self, stage):
        with self.lock:
            restored = self.run.resilience.rollback_to(stage)
            if restored is not None:
                self.run.log("stage_rollback", stage=stage)
            return restored

    def clear(self):
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            self.run.warnings.append("无法清理本机旧进度")
