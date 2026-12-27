"""Trusted file selections stay on the machine that owns the project."""

from pathlib import Path


class DesktopPicker:
    def __init__(self):
        self.window = None

    def _choose(self, kind, **kwargs):
        import webview

        files = self.window.create_file_dialog(
            getattr(webview.FileDialog, kind), **kwargs
        )
        if files:
            return Path(files if isinstance(files, str) else files[0])
        return None

    def folder(self):
        return self._choose("FOLDER")

    def document(self, *, source):
        pattern = "文本 (*.txt;*.md)" if source else "WIR 文件 (*.wir.json)"
        return self._choose("OPEN", file_types=(pattern,))


class BrowserPicker:
    """Show a local OS dialog when the independent browser has no native window."""

    @staticmethod
    def _pick(kind):
        from tkinter import Tk, filedialog

        root = Tk()
        try:
            root.withdraw()
            root.attributes("-topmost", True)
            if kind == "folder":
                path = filedialog.askdirectory(parent=root)
            else:
                pattern = (
                    ("文本", "*.txt *.md")
                    if kind == "source"
                    else ("WIR", "*.wir.json")
                )
                path = filedialog.askopenfilename(parent=root, filetypes=[pattern])
            return Path(path) if path else None
        finally:
            root.destroy()

    def folder(self):
        return self._pick("folder")

    def document(self, *, source):
        return self._pick("source" if source else "project")
