from __future__ import annotations

import json
import sys
import threading
import traceback
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pandas as pd


# ---------------------------------------------------------
# Resolve SMEGROW backend root
# ---------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_DIR = SCRIPT_DIR.parent.parent

if str(REPO_DIR) not in sys.path:
    sys.path.insert(0, str(REPO_DIR))

from ml.models.customer_intelligence.m10_feedback_sentiment.trainer import FeedbackSentimentTrainer


ML_DIR = BACKEND_DIR / "app" / "ml" / "feedback_sentiment"
DATA_DIR = ML_DIR / "data"
RAW_DIR = DATA_DIR / "raw"
MANIFEST_PATH = DATA_DIR / "datasets.json"

RAW_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------
# Helpers
# ---------------------------------------------------------
REVIEW_CANDIDATES = [
    "review",
    "review_text",
    "reviewText",
    "Review Text",
    "text",
    "content",
    "comment",
    "comments",
]

RATING_CANDIDATES = [
    "rating",
    "Rating",
    "overall",
    "stars",
    "star_rating",
    "score",
]

SENTIMENT_CANDIDATES = [
    "sentiment",
    "Sentiment",
    "label",
    "Label",
    "class",
]

PRODUCT_CANDIDATES = [
    "product_name",
    "Product Name",
    "product",
    "Class Name",
    "item_name",
]


def detect_column(columns, candidates):
    for candidate in candidates:
        if candidate in columns:
            return candidate
    lower_map = {str(c).lower(): c for c in columns}
    for candidate in candidates:
        hit = lower_map.get(candidate.lower())
        if hit:
            return hit
    return ""


def safe_dataset_id(path: Path) -> str:
    text = path.stem.lower()
    chars = []
    for ch in text:
        chars.append(ch if ch.isalnum() else "_")
    value = "".join(chars)
    while "__" in value:
        value = value.replace("__", "_")
    return value.strip("_") or "dataset"


def load_manifest():
    if MANIFEST_PATH.exists():
        try:
            return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass

    return {
        "version": 2,
        "description": "SMEGROW feedback sentiment training datasets",
        "datasets": [],
        "balancing": {
            "enabled": True,
            "strategy": "downsample_to_smallest_class",
            "random_state": 42,
            "max_rows_per_class": 60000,
        },
    }


def save_manifest(manifest):
    MANIFEST_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2),
        encoding="utf-8",
    )


# ---------------------------------------------------------
# Main GUI
# ---------------------------------------------------------
class FeedbackTrainerGUI(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("SMEGROW Feedback Sentiment Trainer")
        self.geometry("980x700")
        self.minsize(860, 620)

        self.selected_file = None
        self.preview_df = None
        self.training = False

        self.review_var = tk.StringVar()
        self.rating_var = tk.StringVar()
        self.sentiment_var = tk.StringVar()
        self.product_var = tk.StringVar()
        self.source_mode_var = tk.StringVar(value="rating")

        self.balance_var = tk.BooleanVar(value=True)
        self.max_class_var = tk.StringVar(value="60000")

        self._build_ui()
        self.refresh_manifest_list()

    # -----------------------------------------------------
    # UI
    # -----------------------------------------------------
    def _build_ui(self):
        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")

        ttk.Button(
            top,
            text="Add CSV Dataset",
            command=self.select_csv,
        ).pack(side="left")

        ttk.Button(
            top,
            text="Open Raw Folder",
            command=self.show_raw_folder,
        ).pack(side="left", padx=6)

        ttk.Button(
            top,
            text="Refresh",
            command=self.refresh_manifest_list,
        ).pack(side="left")

        ttk.Button(
            top,
            text="Train Model",
            command=self.start_training,
        ).pack(side="right")

        main = ttk.Panedwindow(self, orient="horizontal")
        main.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        # Left
        left = ttk.Frame(main, padding=8)
        main.add(left, weight=1)

        ttk.Label(
            left,
            text="Configured Datasets",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", pady=(0, 5))

        self.dataset_list = tk.Listbox(left, height=16)
        self.dataset_list.pack(fill="both", expand=True)

        ttk.Button(
            left,
            text="Remove Selected",
            command=self.remove_selected_manifest_entry,
        ).pack(fill="x", pady=(8, 0))

        # Right
        right = ttk.Frame(main, padding=8)
        main.add(right, weight=2)

        ttk.Label(
            right,
            text="Dataset Configuration",
            font=("Segoe UI", 11, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))

        self.file_label = ttk.Label(right, text="No dataset selected")
        self.file_label.grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 8))

        ttk.Label(right, text="Review column").grid(row=2, column=0, sticky="w", pady=4)
        self.review_combo = ttk.Combobox(
            right,
            textvariable=self.review_var,
            state="readonly",
        )
        self.review_combo.grid(row=2, column=1, sticky="ew", pady=4)

        ttk.Label(right, text="Sentiment source").grid(row=3, column=0, sticky="w", pady=4)
        mode_frame = ttk.Frame(right)
        mode_frame.grid(row=3, column=1, sticky="w", pady=4)

        ttk.Radiobutton(
            mode_frame,
            text="Rating",
            variable=self.source_mode_var,
            value="rating",
            command=self._update_mode_state,
        ).pack(side="left")

        ttk.Radiobutton(
            mode_frame,
            text="Existing label",
            variable=self.source_mode_var,
            value="label",
            command=self._update_mode_state,
        ).pack(side="left", padx=8)

        ttk.Label(right, text="Rating column").grid(row=4, column=0, sticky="w", pady=4)
        self.rating_combo = ttk.Combobox(
            right,
            textvariable=self.rating_var,
            state="readonly",
        )
        self.rating_combo.grid(row=4, column=1, sticky="ew", pady=4)

        ttk.Label(right, text="Sentiment column").grid(row=5, column=0, sticky="w", pady=4)
        self.sentiment_combo = ttk.Combobox(
            right,
            textvariable=self.sentiment_var,
            state="disabled",
        )
        self.sentiment_combo.grid(row=5, column=1, sticky="ew", pady=4)

        ttk.Label(right, text="Product column (optional)").grid(row=6, column=0, sticky="w", pady=4)
        self.product_combo = ttk.Combobox(
            right,
            textvariable=self.product_var,
            state="readonly",
        )
        self.product_combo.grid(row=6, column=1, sticky="ew", pady=4)

        ttk.Button(
            right,
            text="Add / Update Manifest",
            command=self.add_to_manifest,
        ).grid(row=7, column=0, columnspan=2, sticky="ew", pady=(10, 4))

        ttk.Separator(right).grid(
            row=8,
            column=0,
            columnspan=2,
            sticky="ew",
            pady=10,
        )

        ttk.Checkbutton(
            right,
            text="Balance sentiment classes",
            variable=self.balance_var,
        ).grid(row=9, column=0, sticky="w")

        ttk.Label(right, text="Maximum rows / class").grid(row=9, column=1, sticky="w")

        ttk.Entry(
            right,
            textvariable=self.max_class_var,
            width=12,
        ).grid(row=10, column=1, sticky="w", pady=4)

        ttk.Button(
            right,
            text="Save Training Settings",
            command=self.save_training_settings,
        ).grid(row=10, column=0, sticky="ew", pady=4)

        ttk.Label(
            right,
            text="Preview / Training Output",
            font=("Segoe UI", 10, "bold"),
        ).grid(row=11, column=0, columnspan=2, sticky="w", pady=(12, 4))

        self.output = tk.Text(right, height=18, wrap="word")
        self.output.grid(row=12, column=0, columnspan=2, sticky="nsew")

        scroll = ttk.Scrollbar(right, command=self.output.yview)
        scroll.grid(row=12, column=2, sticky="ns")
        self.output.configure(yscrollcommand=scroll.set)

        right.columnconfigure(1, weight=1)
        right.rowconfigure(12, weight=1)

    # -----------------------------------------------------
    # Dataset management
    # -----------------------------------------------------
    def select_csv(self):
        filename = filedialog.askopenfilename(
            title="Select customer review dataset",
            filetypes=[
                ("CSV files", "*.csv"),
                ("All files", "*.*"),
            ],
        )

        if not filename:
            return

        source = Path(filename)

        # Copy dataset into raw folder if outside it.
        destination = RAW_DIR / source.name
        if source.resolve() != destination.resolve():
            import shutil
            shutil.copy2(source, destination)

        self.selected_file = destination
        self.file_label.configure(text=str(destination.name))

        try:
            # low_memory=False removes mixed-type warning for unused columns.
            df = pd.read_csv(destination, nrows=500, low_memory=False)
            self.preview_df = df

            columns = [str(c) for c in df.columns]
            optional_columns = [""] + columns

            self.review_combo["values"] = columns
            self.rating_combo["values"] = columns
            self.sentiment_combo["values"] = columns
            self.product_combo["values"] = optional_columns

            self.review_var.set(detect_column(columns, REVIEW_CANDIDATES))
            self.rating_var.set(detect_column(columns, RATING_CANDIDATES))
            self.sentiment_var.set(detect_column(columns, SENTIMENT_CANDIDATES))
            self.product_var.set(detect_column(columns, PRODUCT_CANDIDATES))

            if self.sentiment_var.get() and not self.rating_var.get():
                self.source_mode_var.set("label")
            else:
                self.source_mode_var.set("rating")

            self._update_mode_state()

            self.write_output(
                f"Loaded: {destination.name}\n"
                f"Detected columns: {', '.join(columns)}\n\n"
                f"Preview rows:\n{df.head(5).to_string(index=False)}\n"
            )

        except Exception as exc:
            messagebox.showerror("Dataset Error", str(exc))

    def _update_mode_state(self):
        if self.source_mode_var.get() == "rating":
            self.rating_combo.configure(state="readonly")
            self.sentiment_combo.configure(state="disabled")
        else:
            self.rating_combo.configure(state="disabled")
            self.sentiment_combo.configure(state="readonly")

    def add_to_manifest(self):
        if not self.selected_file:
            messagebox.showwarning("No Dataset", "Select a CSV dataset first.")
            return

        review_column = self.review_var.get().strip()
        if not review_column:
            messagebox.showwarning(
                "Missing Column",
                "Select the review text column.",
            )
            return

        source_mode = self.source_mode_var.get()

        if source_mode == "rating" and not self.rating_var.get().strip():
            messagebox.showwarning(
                "Missing Rating",
                "Select the rating column.",
            )
            return

        if source_mode == "label" and not self.sentiment_var.get().strip():
            messagebox.showwarning(
                "Missing Sentiment",
                "Select the sentiment/label column.",
            )
            return

        manifest = load_manifest()

        entry = {
            "id": safe_dataset_id(self.selected_file),
            "enabled": True,
            "path": f"raw/{self.selected_file.name}",
            "format": "csv",
            "review_column": review_column,
            "sentiment_source": source_mode,
            "product_column": self.product_var.get().strip() or None,
            "source_type": "CUSTOM_REVIEW_DATASET",
        }

        if source_mode == "rating":
            entry["rating_column"] = self.rating_var.get().strip()
        else:
            entry["sentiment_column"] = self.sentiment_var.get().strip()

        datasets = manifest.setdefault("datasets", [])

        # Replace same ID instead of duplicating.
        existing = next(
            (i for i, d in enumerate(datasets) if d.get("id") == entry["id"]),
            None,
        )

        if existing is None:
            datasets.append(entry)
        else:
            datasets[existing] = entry

        save_manifest(manifest)
        self.refresh_manifest_list()

        self.write_output(
            f"Saved dataset to manifest:\n"
            f"{json.dumps(entry, indent=2)}\n"
        )

    def remove_selected_manifest_entry(self):
        selection = self.dataset_list.curselection()
        if not selection:
            return

        index = selection[0]
        manifest = load_manifest()
        datasets = manifest.get("datasets", [])

        if index >= len(datasets):
            return

        removed = datasets.pop(index)
        save_manifest(manifest)
        self.refresh_manifest_list()

        self.write_output(
            f"Removed manifest entry: {removed.get('id')}\n"
        )

    def refresh_manifest_list(self):
        manifest = load_manifest()
        datasets = manifest.get("datasets", [])

        self.dataset_list.delete(0, tk.END)

        for entry in datasets:
            enabled = "ON" if entry.get("enabled", False) else "OFF"
            name = entry.get("id", "unknown")
            path = entry.get("path", "")
            self.dataset_list.insert(
                tk.END,
                f"[{enabled}] {name}  |  {path}",
            )

        balancing = manifest.get("balancing", {})
        self.balance_var.set(bool(balancing.get("enabled", True)))
        self.max_class_var.set(
            str(balancing.get("max_rows_per_class", 60000))
        )

    def save_training_settings(self):
        try:
            max_rows = int(self.max_class_var.get())
            if max_rows <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning(
                "Invalid Value",
                "Maximum rows per class must be a positive integer.",
            )
            return

        manifest = load_manifest()
        manifest["balancing"] = {
            "enabled": bool(self.balance_var.get()),
            "strategy": "downsample_to_smallest_class",
            "random_state": 42,
            "max_rows_per_class": max_rows,
        }

        save_manifest(manifest)
        self.write_output("Training settings saved.\n")

    # -----------------------------------------------------
    # Training
    # -----------------------------------------------------
    def start_training(self):
        if self.training:
            messagebox.showinfo(
                "Training",
                "Training is already running.",
            )
            return

        manifest = load_manifest()
        enabled = [
            d for d in manifest.get("datasets", [])
            if d.get("enabled", False)
        ]

        if not enabled:
            messagebox.showwarning(
                "No Datasets",
                "Add at least one enabled dataset first.",
            )
            return

        self.save_training_settings()

        self.training = True
        self.write_output(
            "\n" + "=" * 60 + "\n"
            "Starting SMEGROW sentiment model training...\n"
            "=" * 60 + "\n"
        )

        thread = threading.Thread(
            target=self._train_worker,
            daemon=True,
        )
        thread.start()

    def _train_worker(self):
        try:
            trainer = FeedbackSentimentTrainer()
            metadata = trainer.train_from_manifest()

            text = (
                "\nTRAINING COMPLETED SUCCESSFULLY\n\n"
                f"Model: {metadata.get('model_name')}\n"
                f"Version: {metadata.get('model_version')}\n"
                f"Algorithm: {metadata.get('algorithm')}\n"
                f"Training rows: {metadata.get('training_rows')}\n"
                f"Train rows: {metadata.get('train_rows')}\n"
                f"Test rows: {metadata.get('test_rows')}\n\n"
                "Metrics:\n"
                f"{json.dumps(metadata.get('metrics', {}), indent=2)}\n"
            )

            self.after(0, lambda: self.write_output(text))
            self.after(
                0,
                lambda: messagebox.showinfo(
                    "Training Complete",
                    "Feedback sentiment model trained successfully.",
                ),
            )

        except Exception:
            error_text = traceback.format_exc()
            self.after(
                0,
                lambda: self.write_output(
                    "\nTRAINING FAILED\n\n" + error_text
                ),
            )
            self.after(
                0,
                lambda: messagebox.showerror(
                    "Training Failed",
                    "Training failed. Check the output panel for details.",
                ),
            )
        finally:
            self.training = False

    # -----------------------------------------------------
    # Misc
    # -----------------------------------------------------
    def write_output(self, text):
        self.output.delete("1.0", tk.END)
        self.output.insert(tk.END, text)
        self.output.see(tk.END)

    def show_raw_folder(self):
        messagebox.showinfo(
            "Raw Dataset Folder",
            str(RAW_DIR),
        )


if __name__ == "__main__":
    app = FeedbackTrainerGUI()
    app.mainloop()
