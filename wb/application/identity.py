"""Studio accounts, per-user credential namespaces and session lifetime."""

import hashlib
import re
import secrets
import threading
from dataclasses import dataclass
from pathlib import Path
from time import monotonic

from ..common import Invalid, atomic, canonical, decode, require, uid


class Unauthorized(Invalid):
    """No usable account or live session."""


@dataclass(frozen=True)
class Account:
    key: str
    name: str


class Accounts:
    """Only the local administration command can provision an identity."""

    def __init__(self, root: Path):
        self.path = root / "accounts.json"
        self.rows = decode(self.path.read_bytes()) if self.path.exists() else {}
        self._dummy = {"salt": secrets.token_hex(16), "digest": "0" * 64}

    @staticmethod
    def _derive(password, salt):
        return hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), 600_000
        ).hex()

    def provision(self, name, password, *, reset=False):
        require(
            re.fullmatch(r"[\w.-]{1,48}", name),
            "用户名仅允许文字、数字、点、连字符和下划线",
        )
        require(12 <= len(password) <= 256, "密码长度为 12 至 256 个字符")
        old = self.rows.get(name.casefold())
        require(bool(old) == reset, "账号不存在" if reset else "账号已存在")
        salt = secrets.token_hex(16)
        record = dict(
            key=old["key"] if old else uid(),
            name=name,
            salt=salt,
            digest=self._derive(password, salt),
            enabled=True,
        )
        self.rows[name.casefold()] = record
        atomic(self.path, canonical(self.rows))

    def disable(self, name):
        require(name.casefold() in self.rows, "账号不存在")
        self.rows[name.casefold()]["enabled"] = False
        atomic(self.path, canonical(self.rows))

    def authenticate(self, name, password):
        row = self.rows.get(name.casefold(), self._dummy)
        match = secrets.compare_digest(
            self._derive(password, row["salt"]), row["digest"]
        )
        if not match or not row.get("enabled"):
            raise Unauthorized("账号或密码无效")
        return Account(row["key"], row["name"])


@dataclass
class Ticket:
    member: object
    issued: float
    last: float


class Sessions:
    """A session owns a workspace. Renewals rotate tokens, not project ownership."""

    def __init__(
        self, accounts, factory, *, clock=monotonic, idle=1800, lifetime=43200
    ):
        self.accounts = accounts
        self.factory = factory
        self.clock = clock
        self.idle = idle
        self.lifetime = lifetime
        self.lock = threading.RLock()
        self.tickets = {}
        self.failures = {}
        self.pending = threading.BoundedSemaphore(3)

    def login(self, username, password, peer):
        if not self.pending.acquire(blocking=False):
            raise Unauthorized("登录繁忙，请稍后再试")
        try:
            with self.lock:
                count, until = self.failures.get(peer, (0, 0))
                if until <= self.clock():
                    count, until = 0, self.clock() + 60
                if count >= 8:
                    raise Unauthorized("登录次数过多，请稍后再试")
            try:
                user = self.accounts.authenticate(username, password)
            except Unauthorized:
                with self.lock:
                    current, end = self.failures.get(peer, (0, until))
                    self.failures[peer] = (
                        (current + 1, end)
                        if end > self.clock()
                        else (1, self.clock() + 60)
                    )
                raise
            self.expire()
            with self.lock:
                self.failures.pop(peer, None)
                old = next(
                    (
                        k
                        for k, t in self.tickets.items()
                        if t.member.account.key == user.key
                    ),
                    None,
                )
                member = self.tickets.pop(old).member if old else self.factory(user)
                token = secrets.token_urlsafe(32)
                self.tickets[token] = Ticket(member, self.clock(), self.clock())
                return dict(token=token, username=user.name)
        finally:
            self.pending.release()

    def _expired(self, t):
        return (
            self.clock() - t.last >= self.idle
            or self.clock() - t.issued >= self.lifetime
        )

    def lookup(self, token):
        with self.lock:
            ticket = self.tickets.get(token)
            if not ticket or self._expired(ticket):
                raise Unauthorized("会话已结束，请重新登录")
            ticket.last = self.clock()
            return ticket.member

    def logout(self, token):
        with self.lock:
            ticket = self.tickets.pop(token, None)
        if ticket:
            ticket.member.close()

    def expire(self, *, all_sessions=False):
        with self.lock:
            tokens = [
                k for k, t in self.tickets.items() if all_sessions or self._expired(t)
            ]
            members = [self.tickets.pop(k).member for k in tokens]
            self.failures = {
                ip: s for ip, s in self.failures.items() if s[1] > self.clock()
            }
        for member in members:
            member.close()
