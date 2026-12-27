"""Probe and authorization lifecycle. Credentials never enter the view model."""

from pathlib import Path

from ..asset_source_settings import LibraryPin
from ..common import atomic, canonical, decode
from ..geometry import BlenderBuilder, detect
from ..library import now
from ..model import DEFAULT_HOST, DEFAULT_MODEL, ModelClient, credential


class Settings:
    def __init__(self, home: Path):
        self.pin = LibraryPin(home)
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
        self.model = ModelClient(
            self.data["model"],
            host=self.data["host"],
            vision=self.data["send"] and self.data["vision"],
        )
        self.builder = None

    def save(self):
        atomic(self.path, canonical(self.data))

    def revoke(self):
        self.data.update(send=False, vision=False)
        self.model.vision = False
        self.save()

    def probe_model(self, model, key, send, vision=False, host=DEFAULT_HOST):
        client = ModelClient(model, host=host, vision=vision and send)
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
