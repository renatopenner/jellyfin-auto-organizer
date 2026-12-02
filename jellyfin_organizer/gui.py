"""Desktop GUI application for Jellyfin Auto Organizer (tkinter)."""

import logging
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import scrolledtext, ttk

from .client import JellyfinClient
from .config import Config
from .organizer import JellyfinOrganizer, OrganizerReport


class _QueueLogHandler(logging.Handler):
    """Forward Python logging records into a thread-safe queue for the GUI."""

    def __init__(self, log_queue: queue.Queue[str]) -> None:
        super().__init__()
        self.log_queue = log_queue

    def emit(self, record: logging.LogRecord) -> None:
        self.log_queue.put(self.format(record))


class OrganizerApp(tk.Tk):
    """Main desktop window for Jellyfin Auto Organizer."""

    def __init__(self, env_file: Path | None = None) -> None:
        super().__init__()
        self.env_file = env_file
        self.title("Jellyfin Auto Organizer — PennerServer")
        self.geometry("760x560")
        self.minsize(680, 480)
        self.configure(bg="#111827")

        self.log_queue: queue.Queue[str] = queue.Queue()
        self._running = False

        self.var_ads = tk.BooleanVar(value=True)
        self.var_metadata = tk.BooleanVar(value=True)
        self.var_subtitles = tk.BooleanVar(value=True)
        self.var_all = tk.BooleanVar(value=False)
        self.var_status = tk.StringVar(value="Pronto para executar.")

        self._build_ui()
        self._setup_logging()
        self.after(150, self._poll_logs)

    def _build_ui(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#111827")
        style.configure("TLabel", background="#111827", foreground="#F9FAFB", font=("Segoe UI", 10))
        style.configure("Header.TLabel", font=("Segoe UI", 15, "bold"), foreground="#60A5FA")
        style.configure("Sub.TLabel", font=("Segoe UI", 9), foreground="#9CA3AF")
        style.configure(
            "TCheckbutton",
            background="#111827",
            foreground="#E5E7EB",
            font=("Segoe UI", 10),
        )
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=8)

        container = ttk.Frame(self, padding=16)
        container.pack(fill=tk.BOTH, expand=True)

        ttk.Label(container, text="Jellyfin Auto Organizer", style="Header.TLabel").pack(anchor="w")
        ttk.Label(
            container,
            text="Categoriza filmes/séries, corrige capas e sinopses, baixa legendas e remove vídeos de propaganda.",
            style="Sub.TLabel",
        ).pack(anchor="w", pady=(2, 12))

        opts = ttk.Frame(container)
        opts.pack(fill=tk.X, pady=(0, 12))

        ttk.Checkbutton(
            opts, text="Excluir vídeos de propaganda (BLUDV.mp4, etc.)", variable=self.var_ads
        ).pack(anchor="w", pady=2)
        ttk.Checkbutton(
            opts, text="Corrigir títulos, capas, sinopses e coleções", variable=self.var_metadata
        ).pack(anchor="w", pady=2)
        ttk.Checkbutton(
            opts, text="Baixar legendas em português (Open Subtitles)", variable=self.var_subtitles
        ).pack(anchor="w", pady=2)
        ttk.Checkbutton(
            opts, text="Verificar todo o catálogo (não só itens recentes)", variable=self.var_all
        ).pack(anchor="w", pady=2)

        btns = ttk.Frame(container)
        btns.pack(fill=tk.X, pady=(0, 10))

        self.btn_run = ttk.Button(
            btns, text="Executar Agora", style="Accent.TButton", command=lambda: self._start_run(False)
        )
        self.btn_run.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_dry = ttk.Button(
            btns, text="Simular (Dry-Run)", command=lambda: self._start_run(True)
        )
        self.btn_dry.pack(side=tk.LEFT)

        ttk.Label(container, textvariable=self.var_status, style="Sub.TLabel").pack(
            anchor="w", pady=(0, 6)
        )

        self.log_box = scrolledtext.ScrolledText(
            container,
            wrap=tk.WORD,
            bg="#0B1220",
            fg="#E5E7EB",
            insertbackground="#F9FAFB",
            font=("Consolas", 9),
            relief=tk.FLAT,
            padx=10,
            pady=10,
        )
        self.log_box.pack(fill=tk.BOTH, expand=True)

    def _setup_logging(self) -> None:
        handler = _QueueLogHandler(self.log_queue)
        handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
        root_logger = logging.getLogger("jellyfin_organizer")
        root_logger.setLevel(logging.INFO)
        root_logger.addHandler(handler)

    def _poll_logs(self) -> None:
        while not self.log_queue.empty():
            msg = self.log_queue.get_nowait()
            self.log_box.insert(tk.END, msg + "\n")
            self.log_box.see(tk.END)
        self.after(150, self._poll_logs)

    def _start_run(self, dry_run: bool) -> None:
        if self._running:
            return
        self._running = True
        self.btn_run.configure(state=tk.DISABLED)
        self.btn_dry.configure(state=tk.DISABLED)
        self.var_status.set("Executando..." if not dry_run else "Simulando (Dry-Run)...")
        self.log_box.delete("1.0", tk.END)

        thread = threading.Thread(target=self._worker, args=(dry_run,), daemon=True)
        thread.start()

    def _worker(self, dry_run: bool) -> None:
        try:
            config = Config.from_env(self.env_file)
            client = JellyfinClient(
                base_url=config.jellyfin_url,
                api_key=config.api_key,
                user_id=config.user_id,
            )
            organizer = JellyfinOrganizer(client=client, config=config, dry_run=dry_run)
            report = organizer.run(
                fix_metadata=self.var_metadata.get(),
                fix_subtitles=self.var_subtitles.get(),
                clean_ads=self.var_ads.get(),
                recent_only=not self.var_all.get(),
            )
            self._log_report(report, dry_run)
            self.after(0, lambda: self.var_status.set("Concluído!"))
        except Exception as exc:  # noqa: BLE001
            self.log_queue.put(f"[ERRO] {exc}")
            self.after(0, lambda: self.var_status.set(f"Erro: {exc}"))
        finally:
            self.after(0, self._finish_run)

    def _log_report(self, report: OrganizerReport, dry_run: bool) -> None:
        mode = "SIMULAÇÃO" if dry_run else "EXECUÇÃO"
        lines = [
            f"\n=== Relatório ({mode}) ===",
            f"Itens verificados  : {report.scanned_items}",
            f"Propagandas excl.  : {len(report.ads_deleted)}",
            *[f"  - {ad}" for ad in report.ads_deleted],
            f"Movidos p/ Séries  : {len(report.episodes_routed)}",
            *[f"  - {r}" for r in report.episodes_routed],
            f"Filmes corrigidos  : {len(report.movies_fixed)}",
            *[f"  - {m}" for m in report.movies_fixed],
            f"Episódios ajustados: {len(report.episodes_fixed)}",
            *[f"  - {e}" for e in report.episodes_fixed],
            f"Séries corrigidas  : {len(report.series_fixed)}",
            *[f"  - {s}" for s in report.series_fixed],
            f"Legendas baixadas  : {len(report.subtitles_downloaded)}",
            *[f"  - {sub}" for sub in report.subtitles_downloaded],
            f"Coleções atualiz.  : {'Sim' if report.collections_refreshed else 'Não'}",
        ]
        if report.warnings:
            lines.append(f"Avisos ({len(report.warnings)}):")
            lines.extend(f"  ! {w}" for w in report.warnings)
        self.log_queue.put("\n".join(lines))

    def _finish_run(self) -> None:
        self._running = False
        self.btn_run.configure(state=tk.NORMAL)
        self.btn_dry.configure(state=tk.NORMAL)


def launch_gui(env_file: Path | None = None) -> int:
    """Start the desktop GUI event loop."""
    app = OrganizerApp(env_file=env_file)
    app.mainloop()
    return 0
