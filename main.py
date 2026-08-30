"""Graphical launcher for sodarx.

Run from the repository root:

    python main.py

The GUI uses only Python's standard library and reuses the public sodarx
parser, quality, standardization and export functions.
"""

from __future__ import annotations

import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if SRC.is_dir():
    sys.path.insert(0, str(SRC))


try:
    from sodarx.parser import parse_file, parse_folder
    from sodarx.quality import (
        QualityFlag,
        build_quality_masks,
        field_summaries,
        summarize_quality,
    )
    from sodarx.standardize import (
        export_csv,
        export_json,
        export_netcdf,
        height_statistics,
        infer_height_grid,
    )
except ImportError as exc:  # pragma: no cover - shown when Python is misconfigured
    print(f"Unable to import sodarx: {exc}", file=sys.stderr)
    sys.exit(1)


FIELD_ORDER = ("V", "D", "SN1", "SN2", "SN3", "DA1", "DA2", "DA3")


class SodarxApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.records = []
        self.current_path = ""
        self.current_fields = []

        self.root.title("sodarx - METEK SDR wind-profile toolkit")
        self.root.geometry("1120x760")
        self.root.minsize(900, 620)
        self._configure_style()
        self._build_ui()

    def _configure_style(self) -> None:
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame", background="#f4f6f8")
        style.configure("TLabel", background="#f4f6f8", foreground="#202124")
        style.configure("Header.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("Status.TLabel", font=("Segoe UI", 9))
        style.configure(
            "Accent.TButton",
            font=("Segoe UI", 10, "bold"),
            padding=(10, 5),
        )
        style.configure("TNotebook", background="#f4f6f8")
        style.configure("TNotebook.Tab", padding=(12, 6))

    def _build_ui(self) -> None:
        self._build_header()
        self._build_notebook()
        self._build_statusbar()

    def _build_header(self) -> None:
        header = ttk.Frame(self.root, padding=(10, 8))
        header.pack(fill="x")

        title = ttk.Label(
            header,
            text="sodarx",
            style="Header.TLabel",
        )
        title.grid(row=0, column=0, padx=(0, 16), sticky="w")

        ttk.Button(
            header,
            text="Open file",
            command=self.open_file,
        ).grid(row=0, column=1, padx=(0, 6))

        ttk.Button(
            header,
            text="Open folder",
            command=self.open_folder,
        ).grid(row=0, column=2, padx=(0, 16))

        self.path_var = tk.StringVar(value="No file selected")
        path_entry = ttk.Entry(header, textvariable=self.path_var, state="readonly")
        path_entry.grid(row=0, column=3, padx=(0, 10), sticky="ew")

        ttk.Button(
            header,
            text="Parse",
            command=self.parse_current,
            style="Accent.TButton",
        ).grid(row=0, column=4)

        header.columnconfigure(3, weight=1)

        controls = ttk.Frame(header)
        controls.grid(row=1, column=0, columnspan=5, pady=(8, 0), sticky="w")

        ttk.Label(controls, text="Folder max files:").pack(side="left", padx=(0, 4))
        self.max_files_var = tk.StringVar(value="100")
        ttk.Spinbox(
            controls,
            from_=0,
            to=100000,
            width=7,
            textvariable=self.max_files_var,
        ).pack(side="left", padx=(0, 18))

        ttk.Label(controls, text="Exports:").pack(side="left", padx=(0, 4))
        ttk.Button(controls, text="NetCDF (.nc)", command=self.export_netcdf).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(controls, text="CSV (summaries)", command=self.export_csv).pack(
            side="left", padx=(0, 6)
        )
        ttk.Button(controls, text="JSON (summaries)", command=self.export_json).pack(
            side="left"
        )

    def _build_notebook(self) -> None:
        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(4, 0))

        self.overview_tab = ttk.Frame(self.notebook)
        self.stats_tab = ttk.Frame(self.notebook)
        self.preview_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.overview_tab, text="Quality summary")
        self.notebook.add(self.stats_tab, text="Height statistics")
        self.notebook.add(self.preview_tab, text="Height-time preview")

        self._build_overview_tab()
        self._build_stats_tab()
        self._build_preview_tab()

    def _build_overview_tab(self) -> None:
        frame = ttk.Frame(self.overview_tab, padding=10)
        frame.pack(fill="both", expand=True)

        columns = ("field", "valid", "suspect", "missing", "invalid", "total", "valid_frac")
        self.overview_tree = ttk.Treeview(
            frame,
            columns=columns,
            show="headings",
            height=18,
        )
        headings = {
            "field": "Field",
            "valid": "Valid",
            "suspect": "Suspect",
            "missing": "Missing",
            "invalid": "Invalid",
            "total": "Total",
            "valid_frac": "Valid %",
        }
        widths = {
            "field": 90,
            "valid": 80,
            "suspect": 80,
            "missing": 80,
            "invalid": 80,
            "total": 80,
            "valid_frac": 80,
        }
        for key in columns:
            self.overview_tree.heading(key, text=headings[key])
            self.overview_tree.column(key, width=widths[key], anchor="center")
        self.overview_tree.column("field", anchor="w")

        scroll = ttk.Scrollbar(frame, orient="vertical", command=self.overview_tree.yview)
        self.overview_tree.configure(yscrollcommand=scroll.set)
        self.overview_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def _build_stats_tab(self) -> None:
        frame = ttk.Frame(self.stats_tab, padding=10)
        frame.pack(fill="both", expand=True)

        selector = ttk.Frame(frame)
        selector.pack(fill="x", pady=(0, 8))
        ttk.Label(selector, text="Field:").pack(side="left", padx=(0, 6))
        self.stats_field_var = tk.StringVar(value="V")
        self.stats_field_combo = ttk.Combobox(
            selector,
            textvariable=self.stats_field_var,
            state="readonly",
            width=12,
        )
        self.stats_field_combo.pack(side="left", padx=(0, 10))
        ttk.Button(
            selector,
            text="Refresh",
            command=self.refresh_height_stats,
        ).pack(side="left")

        tree_frame = ttk.Frame(frame)
        tree_frame.pack(fill="both", expand=True)
        columns = ("height", "n", "mean", "std", "min", "max")
        self.stats_tree = ttk.Treeview(
            tree_frame,
            columns=columns,
            show="headings",
            height=20,
        )
        headings = {
            "height": "Height (m)",
            "n": "N",
            "mean": "Mean",
            "std": "Std",
            "min": "Min",
            "max": "Max",
        }
        for key in columns:
            self.stats_tree.heading(key, text=headings[key])
            self.stats_tree.column(key, width=100 if key == "height" else 80, anchor="center")
        self.stats_tree.column("height", anchor="w")
        scroll = ttk.Scrollbar(tree_frame, orient="vertical", command=self.stats_tree.yview)
        self.stats_tree.configure(yscrollcommand=scroll.set)
        self.stats_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def _build_preview_tab(self) -> None:
        frame = ttk.Frame(self.preview_tab, padding=10)
        frame.pack(fill="both", expand=True)

        selector = ttk.Frame(frame)
        selector.pack(fill="x", pady=(0, 8))
        ttk.Label(selector, text="Field:").pack(side="left", padx=(0, 6))
        self.preview_field_var = tk.StringVar(value="V")
        self.preview_field_combo = ttk.Combobox(
            selector,
            textvariable=self.preview_field_var,
            state="readonly",
            width=12,
        )
        self.preview_field_combo.pack(side="left", padx=(0, 10))
        ttk.Button(
            selector,
            text="Refresh preview",
            command=self.refresh_preview,
        ).pack(side="left")

        canvas_frame = ttk.Frame(frame)
        canvas_frame.pack(fill="both", expand=True)
        self.preview_canvas = tk.Canvas(
            canvas_frame,
            background="#ffffff",
            highlightthickness=0,
        )
        self.preview_canvas.pack(fill="both", expand=True)

        legend = ttk.Frame(canvas_frame)
        legend.pack(fill="x", pady=(6, 0))
        for label, color in (
            ("Valid", "#2e7d32"),
            ("Suspect", "#f9a825"),
            ("Missing", "#90a4ae"),
            ("Invalid", "#c62828"),
        ):
            swatch = tk.Canvas(legend, width=14, height=14, background=color, highlightthickness=0)
            swatch.pack(side="left", padx=(0, 3))
            ttk.Label(legend, text=label).pack(side="left", padx=(0, 12))

    def _build_statusbar(self) -> None:
        self.status_var = tk.StringVar(value="Ready. Select a file or folder and click Parse.")
        status = ttk.Label(
            self.root,
            textvariable=self.status_var,
            style="Status.TLabel",
            padding=(10, 5),
            anchor="w",
        )
        status.pack(fill="x", side="bottom")

    def open_file(self) -> None:
        path = filedialog.askopenfilename(
            title="Select a METEK SDR file",
            filetypes=(
                ("SDR files", "*.SDR *.sdr *.gz"),
                ("All files", "*.*"),
            ),
        )
        if path:
            self._set_path(path)
            self.parse_current()

    def open_folder(self) -> None:
        path = filedialog.askdirectory(title="Select a SODAR archive folder")
        if path:
            self._set_path(path)
            self.parse_current()

    def _set_path(self, path: str) -> None:
        self.current_path = path
        self.path_var.set(path)

    def parse_current(self) -> None:
        if not self.current_path:
            messagebox.showwarning("No input", "Select a file or folder first.")
            return
        self.status_var.set("Parsing input...")
        self._run_async(
            lambda: self._parse_data(),
            self._on_parse_done,
            self._on_error,
        )

    def _parse_data(self):
        path = Path(self.current_path)
        if path.is_dir():
            try:
                max_files = int(self.max_files_var.get())
            except ValueError:
                max_files = 0
            records = parse_folder(path, max_files=max_files or None)
        else:
            records = parse_file(path)
        if not records:
            raise ValueError("No SDR records were found in the selected input.")
        return records

    def _on_parse_done(self, records) -> None:
        self.records = records
        self.current_fields = self._numeric_fields()
        self._update_field_selectors()
        self.refresh_overview()
        self.refresh_height_stats()
        self.refresh_preview()
        summary = summarize_quality(records)
        v_summary = field_summaries(records, ["V"]).get("V", {})
        self.status_var.set(
            f"Parsed {summary.records} records from {summary.files} file(s); "
            f"{summary.height_slots} height slots; valid={summary.valid_cells}, "
            f"suspect={summary.suspect_cells}, missing={summary.missing_cells}, "
            f"invalid={summary.invalid_cells}; V valid={v_summary.get('valid', 0)}, "
            f"V suspect={v_summary.get('suspect', 0)}, "
            f"V missing={v_summary.get('missing', 0)}."
        )

    def _numeric_fields(self) -> list[str]:
        ordered = []
        for field in FIELD_ORDER:
            if any(record.has(field) for record in self.records) and field not in ordered:
                ordered.append(field)
        seen = set(ordered)
        for record in self.records:
            for field in sorted(record.fields):
                if field.startswith("ER"):
                    continue
                if field not in seen:
                    seen.add(field)
                    ordered.append(field)
        return ordered

    def _update_field_selectors(self) -> None:
        fields = self.current_fields or []
        self.stats_field_combo["values"] = fields
        self.preview_field_combo["values"] = fields
        if fields:
            if self.stats_field_var.get() not in fields:
                self.stats_field_var.set(fields[0])
            if self.preview_field_var.get() not in fields:
                self.preview_field_var.set(fields[0])

    def refresh_overview(self) -> None:
        for item in self.overview_tree.get_children():
            self.overview_tree.delete(item)
        if not self.records or not self.current_fields:
            return
        summaries = field_summaries(self.records, self.current_fields)
        for field in self.current_fields:
            item = summaries.get(field, {})
            total = item.get("total") or 0
            valid_frac = item.get("valid_frac")
            text = "%.2f" % (valid_frac * 100) if valid_frac is not None else "-"
            self.overview_tree.insert(
                "",
                "end",
                values=(
                    field,
                    item.get("valid", 0),
                    item.get("suspect", 0),
                    item.get("missing", 0),
                    item.get("invalid", 0),
                    total,
                    text,
                ),
            )

    def refresh_height_stats(self) -> None:
        for item in self.stats_tree.get_children():
            self.stats_tree.delete(item)
        if not self.records:
            return
        field = self.stats_field_var.get()
        if not field:
            return
        stats = height_statistics(self.records, field)
        for height in sorted(stats, key=float):
            row = stats[height]
            self.stats_tree.insert(
                "",
                "end",
                values=(
                    height,
                    row.get("n", 0),
                    self._fmt(row.get("mean")),
                    self._fmt(row.get("std")),
                    self._fmt(row.get("min")),
                    self._fmt(row.get("max")),
                ),
            )

    def refresh_preview(self) -> None:
        self.preview_canvas.delete("all")
        if not self.records:
            return
        field = self.preview_field_var.get()
        if not field:
            return
        records = self.records[:300]
        grid = infer_height_grid(self.records)
        if not grid:
            return
        canvas = self.preview_canvas
        canvas.update_idletasks()
        width = max(canvas.winfo_width(), 700)
        height = max(canvas.winfo_height(), 360)
        left, right, top, bottom = 70, 20, 30, 40
        plot_w = width - left - right
        plot_h = height - top - bottom
        cell_w = max(1.0, plot_w / max(len(records), 1))
        cell_h = plot_h / len(grid)
        colors = {
            QualityFlag.VALID: "#2e7d32",
            QualityFlag.SUSPECT: "#f9a825",
            QualityFlag.MISSING: "#90a4ae",
            QualityFlag.INVALID: "#c62828",
        }
        canvas.create_text(
            left / 2,
            height / 2,
            text="Height (m)",
            angle=90,
            font=("Segoe UI", 9),
        )
        canvas.create_text(width / 2, 14, text="Record index", font=("Segoe UI", 9))
        for record_index, record in enumerate(records):
            values = record.get(field)
            masked = build_quality_masks(record)
            flags = masked.flags.get(field, [])
            for height_index, h in enumerate(grid):
                x0 = left + record_index * cell_w
                y0 = top + (len(grid) - height_index - 1) * cell_h
                x1 = min(x0 + cell_w + 1, left + plot_w)
                y1 = min(y0 + cell_h + 1, top + plot_h)
                if height_index < len(values) and height_index < len(flags):
                    flag = flags[height_index]
                    color = colors.get(flag, "#eeeeee")
                else:
                    color = "#eeeeee"
                canvas.create_rectangle(x0, y0, x1, y1, fill=color, outline="")
        for height_index, h in enumerate(grid):
            y = top + (len(grid) - height_index - 1 + 0.5) * cell_h
            canvas.create_text(
                left - 8,
                y,
                text=("%.0f" % h),
                anchor="e",
                font=("Segoe UI", 8),
            )
        for i in range(0, len(records), max(1, len(records) // 8)):
            x = left + i * cell_w
            canvas.create_text(
                x,
                height - 18,
                text=str(i + 1),
                anchor="n",
                font=("Segoe UI", 8),
            )

    @staticmethod
    def _fmt(value) -> str:
        if value is None:
            return "-"
        try:
            return "%.3f" % float(value)
        except (TypeError, ValueError):
            return str(value)

    def export_netcdf(self) -> None:
        if not self.records:
            messagebox.showwarning("No data", "Parse an input first.")
            return
        path = filedialog.asksaveasfilename(
            title="Export NetCDF4",
            defaultextension=".nc",
            filetypes=(("NetCDF4", "*.nc"), ("All files", "*.*")),
        )
        if not path:
            return
        try:
            export_netcdf(self.records, path, field_names=self.current_fields or ["V"])
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))
            return
        self.status_var.set(f"NetCDF4 export written: {path}")

    def export_csv(self) -> None:
        self._export_summary("Comma-separated summary", ".csv", export_csv)

    def export_json(self) -> None:
        self._export_summary("JSON summary", ".json", export_json)

    def _export_summary(self, title, extension, writer) -> None:
        if not self.records:
            messagebox.showwarning("No data", "Parse an input first.")
            return
        path = filedialog.asksaveasfilename(
            title=title,
            defaultextension=extension,
            filetypes=((title, f"*{extension}"), ("All files", "*.*")),
        )
        if not path:
            return
        try:
            writer(self.records, path)
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))
            return
        self.status_var.set(f"Summary export written: {path}")

    def _run_async(self, work, on_success, on_error) -> None:
        def worker() -> None:
            try:
                result = work()
                self.root.after(0, lambda: self._finish_async(on_success, result, None))
            except Exception as exc:
                self.root.after(0, lambda: self._finish_async(on_success, None, exc))

        threading.Thread(target=worker, daemon=True).start()

    def _finish_async(self, on_success, result, error) -> None:
        if error is not None:
            self._on_error(error)
        else:
            on_success(result)

    def _on_error(self, error: Exception) -> None:
        self.status_var.set("Parsing failed.")
        messagebox.showerror("sodarx", str(error))


def main() -> int:
    root = tk.Tk()
    app = SodarxApp(root)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
