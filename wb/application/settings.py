"""Probe and authorization lifecycle. Credentials never enter the view model."""

from pathlib import Path

from ..asset_source_settings import LibraryPin
from ..common import atomic, canonical, decode
from ..geometry import BlenderBuilder, detect
from ..library import now
from ..model import DEFAULT_HOST, DEFAULT_MODEL, ModelClient, credential


class Settings:
    def __init__(self, home: Path, *, owner=None, pin=None, hosts=None):
        self.pin = pin if pin is not None else LibraryPin(home)
        self.owner = owner
        self.hosts = hosts
        self.path = home / "settings.json"
        self.data = dict(
            model=DEFAULT_MODEL,
            host=DEFAULT_HOST,
            blender=detect(),
            send=False,
            vision=False,
        )
        if self.path.exists():
            saved = decode(self.path.read_bytes())
            self.data.update(
                {k: saved[k] for k in (*self.data, "probe", "cube") if k in saved}
            )
        self.model = self.client(
            self.data["model"],
            host=self.data["host"],
            vision=self.data["send"] and self.data["vision"],
        )
        self.builder = None

    def client(self, model, *, host, vision):
        if self.owner is None:
            return ModelClient(model, host=host, vision=vision)
        return ModelClient(model, host=host, vision=vision, credential_owner=self.owner)

    def save(self):
        atomic(self.path, canonical(self.data))

    def revoke(self):
        self.data.update(send=False, vision=False)
        self.model.vision = False
        self.save()

    def probe_model(self, model, key, send, vision=False, host=DEFAULT_HOST):
        client = self.client(model, host=host, vision=vision and send)
        if self.hosts is not None:
            from ..common import require

            require(client.host in self.hosts, "该模型服务尚未在工作室登记")
        if key:
            credential(client.ref, value=key)
        self.model = client
        self.data.pop("probe", None)
        self.data.update(model=model, host=client.host, send=send, vision=client.vision)
        self.save()
        result = client.probe()
        self.data["probe"] = dict(at=now(), model=model, host=client.host)
        self.save()
        return result

    def probe_builder(self, path):
        self.builder = None
        self.data.pop("cube", None)
        builder = BlenderBuilder(path)
        result = builder.build("cube", {})[1]
        self.data.update(blender=path, cube=result)
        self.save()
        self.builder = builder
        return result
