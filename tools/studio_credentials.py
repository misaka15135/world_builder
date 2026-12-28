"""Studio-1 Windows credential isolation smoke. Uses disposable IDs and no network."""

import secrets
from contextlib import ExitStack
from itertools import product

from wb import VERSION
from wb.common import uid
from wb.model import ModelClient, credential


def check():
    import win32cred

    accounts = (uid(), uid())
    hosts = ("one.example.invalid", "two.example.invalid")
    with ExitStack() as cleanup:
        saved = {}
        for owner, host in product(accounts, hosts):
            ref = ModelClient(host=host, credential_owner=owner).ref
            if not ref.startswith(f"WorldBuilder.Studio.{owner}.") or ref in saved:
                raise RuntimeError("Unexpected model credential scope")
            value = secrets.token_hex(24)
            cleanup.callback(win32cred.CredDelete, ref, 1)
            if credential(ref, value) != value:
                raise RuntimeError("Stored value mismatch")
            saved[ref] = value
        for owner, host in product(accounts, hosts):
            ref = ModelClient(host=host, credential_owner=owner).ref
            if credential(ref) != saved[ref]:
                raise RuntimeError("Wrong service or member")
    print(
        VERSION,
        "Windows credential readback OK / 2 members x 2 hosts / temporary entries removed / no network",
    )


if __name__ == "__main__":
    check()
