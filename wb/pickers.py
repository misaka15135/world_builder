"""Trusted file selections stay on the machine that owns the project."""

from pathlib import Path


def _confirm_source(name, text, share):
    """Preview exactly the local text being imported, without a second file read."""
    from tkinter import BooleanVar, Tk, ttk
    from tkinter.scrolledtext import ScrolledText

    window = Tk()
    window.title("核对项目资料")
    window.attributes("-topmost", True)
    permission = BooleanVar(window, value=share)
    decision = None

    def accept():
        nonlocal decision
        decision = permission.get()
        window.quit()

    try:
        window.protocol("WM_DELETE_WINDOW", window.quit)
        ttk.Label(window, text=f"{name} · UTF-8 · {len(text)} 字符").pack(
            anchor="w", padx=12, pady=8
        )
        preview = ScrolledText(window, wrap="word", width=84, height=24)
        preview.insert("1.0", text)
        preview.configure(state="disabled")
        preview.pack(fill="both", expand=True, padx=12)
        ttk.Checkbutton(
            window, text="允许向模型引用此文件摘录", variable=permission
        ).pack(anchor="w", padx=12, pady=8)
        ttk.Button(window, text="导入或替换同名资料", command=accept).pack(
            side="right", padx=12, pady=8
        )
        ttk.Button(window, text="取消", command=window.quit).pack(side="right")
        window.mainloop()
        return decision
    finally:
        window.destroy()


class DesktopPicker:
    confirm_source = staticmethod(_confirm_source)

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

    confirm_source = staticmethod(_confirm_source)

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
