"""Single active creation job, expiring choices and a recoverable task report."""

import threading
from copy import deepcopy
from pathlib import Path

from ..common import atomic, canonical, inside, require, uid
from ..creation import CreationFlow
from ..progressive import BuildStream
from .projects import ProjectSession
from .settings import Settings


class JobController:
    def __init__(self, home: Path, lock: threading.RLock):
        self.recovery = home / "recovery"
        self.lock = lock
        self.flow = None
        self.plan = None
        self.answer = None
        self.gate = threading.Event()
        self.waiting_timer = None
        self.completed = {}
        self.thread = None
        self.request = None
        self.dimensions = None

    @property
    def running(self):
        return self.flow is not None

    def session(self):
        active = None
        if self.running and self.request is not None:
            active = dict(id=self.flow.run.id, args=deepcopy(self.request))
        return dict(running=self.running, activeJob=active)

    def reset(self):
        require(not self.running, "请等待当前任务完成或停止")
        self.completed = {}
        self.dimensions = None

    def shutdown(self, release):
        """Release the project only after the cancelled worker has stopped."""
        with self.lock:
            self.stop()
            worker = self.thread
        if worker and worker.is_alive():
            worker.join(timeout=3)
        if worker and worker.is_alive():

            def finish():
                worker.join()
                release()

            threading.Thread(target=finish, daemon=True).start()
        else:
            release()

    def status(self, cursor=0, stream=False, brief=False):
        if not self.flow:
            if brief and self.completed:
                report = self.completed.get("report", {})
                return dict(
                    self.completed,
                    report={
                        k: report.get(k)
                        for k in ("run_id", "outcome", "cancelled", "timing")
                    },
                )
            return self.completed
        run = self.flow.run
        # Polling must stay available while the worker holds its commit lock.
        calls = tuple(run.calls)
        pending = sum("response" not in c and "error" not in c for c in calls)
        latest = next(
            (
                e["reason"]
                for e in reversed(run.events)
                if e["event"] == "design_rejected" and e.get("reason")
            ),
            None,
        )
        timing = run.timing.snapshot()
        return dict(
            running=True,
            requestId=(self.request or {}).get("requestId"),
            stage=run.stage,
            id=run.id,
            count=len(calls),
            elapsedMs=timing["elapsedMs"],
            humanWaitMs=timing["humanWaitMs"],
            activeMs=timing["activeMs"],
            stopping=not run.active(),
            inFlight=pending,
            lastCorrection=latest[:180] if latest else None,
            repairs=run.repairs,
            plan=self.plan,
            dimensions=self.dimensions if stream and not cursor else None,
            frames=run.frame.since(cursor) if stream and run.frame else [],
        )

    def wait_for_choice(self, plan):
        with self.lock:
            run = self.flow.run
            run.check()
            self.gate.clear()
            self.answer = None
            self.plan = dict(plan, choiceId=uid())
            if getattr(run, "resolved", None) and plan.get("target"):
                self.plan["resolved"] = run.resolved
            run.timing.wait()
            self.waiting_timer = run.timing
        # The request thread must be able to acquire the lock to answer or cancel.
        while not self.gate.wait(0.2):
            run.check()
        run.check()
        return self.answer

    def _end_wait(self):
        if self.waiting_timer is not None:
            self.waiting_timer.resume()
            self.waiting_timer = None

    def confirm(self, id, choiceId=None, revision=None, choice=None):
        plan = self.plan
        require(
            self.flow
            and self.flow.run.id == id
            and plan
            and plan["choiceId"] == choiceId,
            "确认已过期",
        )
        if plan.get("kind") == "recovery":
            require(choice in plan["options"] and revision is None, "修复选项无效")
            answer = choice
        else:
            require(choice is None, "普通确认不接受修复选项")
            require(not plan.get("error") or revision is not None, "请先修正草案")
            if revision is not None:
                require(
                    "draft" in plan
                    and isinstance(revision, dict)
                    and isinstance(revision.get("draft"), dict),
                    "草案无效",
                )
            answer = revision if revision is not None else True
            if answer is True and plan.get("kind") == "compose":
                self.dimensions = dict(
                    name=plan["name"],
                    size=plan["size"],
                    items=[
                        dict(name=i["name"], size=i["size"], count=i["count"])
                        for i in plan["items"]
                    ],
                )
        self.answer = answer
        self._end_wait()
        self.plan = None
        self.gate.set()

    def create_flow(self, projects: ProjectSession, settings: Settings):
        library = projects.catalog()
        flow = CreationFlow(
            projects.project(),
            library,
            settings.model,
            settings.builder,
            self.wait_for_choice,
            library.data["web"],
        )
        with flow.run.timing.measure("resourceMs"):
            flow.asset_library = settings.pin.refresh()
        if settings.pin.status["state"] == "unavailable":
            flow.run.warnings.append(
                "共享库不可用或索引已变化，未接入。请在本机配置中重新选择。"
            )
        return flow

    def start(self, projects: ProjectSession, settings: Settings, args: dict):
        require(not self.flow, "请等待当前任务完成或停止")
        require(
            settings.model.ready and settings.data["send"], "请先允许发送并检测模型连接"
        )
        project = projects.project()
        require(
            not project.candidate
            or (args.get("target") or args.get("locate"))
            and args.get("source") == project.candidate.id,
            "请选择当前候选中的对象或先处理候选",
        )
        flow = self.create_flow(projects, settings)
        flow.run.frame = BuildStream(flow.run, project.doc)
        flow.run.choose = self.wait_for_choice
        flow.run.resume_home = self.recovery
        self.flow = flow
        self.request = dict(args)
        self.dimensions = None
        self.completed = {}
        self.plan = None
        self.thread = threading.Thread(
            target=self._execute, args=(flow, args), daemon=True
        )
        try:
            self.thread.start()
        except RuntimeError:
            self.flow = None
            self.request = None
            raise
        return flow.run.id

    def stop(self, id=None):
        if id is not None:
            require(self.flow and self.flow.run.id == id, "任务已过期")
        if self.flow:
            self._end_wait()
            self.flow.cancel()
            self.plan = None
            self.gate.set()

    def _execute(self, flow, args):
        status = {}
        if args.get("requestId"):
            status.update(requestId=args["requestId"], id=flow.run.id)
        try:
            status["result"] = flow.execute(
                args.get("text", ""),
                args.get("target"),
                args.get("study"),
                args.get("source"),
                args.get("component"),
                **({"locate": True} if args.get("locate") else {}),
            )
            status["warnings"] = flow.run.warnings
        except Exception as exc:
            status["error"] = str(exc) or "任务失败"
        try:
            flow.run.timing.resume()
            status["report"] = flow.run.report()
            path = inside(flow.project.file.root, "tasks/" + flow.run.id + ".json")
            atomic(path, canonical(status["report"]))
        except Exception:
            status["logError"] = "无法保存任务记录"
        finally:
            with self.lock:
                self.completed = status
                self.waiting_timer = None
                self.request = None
                self.plan = self.flow = None
