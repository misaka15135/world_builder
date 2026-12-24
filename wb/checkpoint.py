"""Local proposal recovery. Only reuse checked replies, never approvals or WIR writes."""

from copy import deepcopy
from threading import Lock

from . import VERSION
from .common import atomic, canonical, decode, digest, inside, require


class Checkpoint:
    def __init__(self, run, text):
        self.run = run
        self.lock = Lock()
        self.old = {}
        self.rows = {}
        self.closed = False
        identity = [VERSION, run.base, run.model.model, text]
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
        with self.lock:
            if self.closed:
                return
            self.rows[key] = deepcopy(reply)
            try:
                seed = self.run.site_seed
                checksum = digest(canonical([self.key, seed, self.rows]))
                raw = canonical(
                    dict(key=self.key, seed=seed, rows=self.rows, digest=checksum)
                )
                require(len(raw) <= 16_000_000, "恢复文件超限")
                atomic(self.path, raw)
            except (OSError, ValueError, TypeError):
                self.closed = True
                self.run.warnings.append("本机无法继续保存断点，本次生成不受影响")

    def clear(self):
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            self.run.warnings.append("无法清理本机旧进度")
