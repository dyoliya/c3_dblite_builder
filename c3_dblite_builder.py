# -------------------------ABOUT --------------------------
#
# Tool: C3 Google Sheet DBLite Builder
# Purpose: Read C3 opt-out rows from a Google Sheet, append unique rows
#          to a daily SQLite DB, then write c3_id/date_uploaded markers
#          back to the Google Sheet.
# Developer: dyoliya
# Created: 2026-05-26
# © 2026 dyoliya. All rights reserved.
#
# ---------------------------------------------------------

import os
import threading
from tkinter import messagebox

import customtkinter as ctk

from c3_config import TABLE_NAME, TOOL_PREFIX
from c3_paths import get_daily_db_path
from c3_db import connect_sqlite, ensure_c3_table, insert_unique_c3_rows
from c3_google_sheets import read_sheet_records, update_sheet_markers, get_service_account_path
from c3_transform import prepare_sheet_records
from c3_audit_log import write_audit_log
from c3_csv_exports import generate_opt_out_medium_csvs


class C3SheetImporterApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.PANEL_BG = "#273946"
        self.APP_BG = "#fff6de"
        self.ACCENT = "#CB1F47"
        self.ACCENT_HOVER = "#ffab4c"
        self.TEXT_DARK = "#273946"

        self.title("C3: Google Sheet DBLite Builder [v1.0.0]")
        self.geometry("520x720")
        self.resizable(False, True)
        self.minsize(520, 650)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")
        self.configure(fg_color=self.APP_BG)

        self.main_frame = ctk.CTkFrame(self, fg_color=self.APP_BG, corner_radius=12)
        self.main_frame.pack(fill="both", expand=True, padx=10, pady=10)

        self.title_label = ctk.CTkLabel(
            self.main_frame,
            text="C3 Google Sheet DBLite Builder Tool",
            font=ctk.CTkFont(size=20, weight="bold"),
            text_color=self.TEXT_DARK,
        )
        self.title_label.pack(pady=(12, 6))

        input_tab = self._create_locked_tab_section(title="I m p o r t", height=245)
        self._setup_import_tab(input_tab)

        self.progress = ctk.CTkProgressBar(
            self.main_frame,
            width=480,
            fg_color=self.PANEL_BG,
            progress_color=self.ACCENT,
        )
        self.progress.set(0)
        self.progress.pack(pady=10)

        self.progress_label = ctk.CTkLabel(
            self.main_frame,
            text="0%",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=self.TEXT_DARK,
        )
        self.progress_label.pack(pady=(0, 8))

        self.log_container = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.log_container.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.log_container.grid_rowconfigure(1, weight=1)
        self.log_container.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            self.log_container,
            text="Activity Log",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color=self.TEXT_DARK,
        ).grid(row=0, column=0, sticky="w", padx=10, pady=(0, 4))

        self.log_box = ctk.CTkTextbox(
            self.log_container,
            fg_color="#ffffff",
            text_color=self.TEXT_DARK,
        )
        self.log_box.grid(row=1, column=0, sticky="nsew", padx=0, pady=0)
        self.log_box.configure(state="disabled")

        self.after(300, self._log_startup_info)

    def _create_locked_tab_section(self, title: str, height: int):
        tab_font = ctk.CTkFont(size=12, weight="bold")
        tv = ctk.CTkTabview(self.main_frame, width=480, height=height)
        tv.configure(
            fg_color=self.PANEL_BG,
            segmented_button_fg_color=self.APP_BG,
            segmented_button_selected_color=self.PANEL_BG,
            segmented_button_selected_hover_color=self.PANEL_BG,
            segmented_button_unselected_color=self.PANEL_BG,
            text_color=self.ACCENT_HOVER,
            text_color_disabled=self.ACCENT_HOVER,
        )
        tv.pack(fill="x", padx=10, pady=(10, 8), anchor="w")
        tv.configure(anchor="w")

        tab = tv.add(title)

        try:
            tv._segmented_button.grid_configure(sticky="w")
            btn = tv._segmented_button._buttons_dict[title]
            btn.configure(width=140, height=35)
            tv._segmented_button.configure(state="disabled", font=tab_font)
            for b in tv._segmented_button._buttons_dict.values():
                b.configure(state="disabled")
        except Exception:
            pass

        return tab

    def _setup_import_tab(self, tab):
        label_w = 130

        row1 = ctk.CTkFrame(tab, fg_color="transparent")
        row1.pack(fill="x", padx=10, pady=(12, 8), anchor="w")

        ctk.CTkLabel(row1, text="Google Sheet Link:", width=label_w, anchor="w", text_color=self.APP_BG).pack(side="left")
        self.sheet_url_entry = ctk.CTkEntry(row1, width=300, placeholder_text="Paste Google Sheet link here")
        self.sheet_url_entry.pack(side="left", fill="x", expand=True)

        row2 = ctk.CTkFrame(tab, fg_color="transparent")
        row2.pack(fill="x", padx=10, pady=(6, 8), anchor="w")

        ctk.CTkLabel(row2, text="Worksheet Name:", width=label_w, anchor="w", text_color=self.APP_BG).pack(side="left")
        self.worksheet_entry = ctk.CTkEntry(row2, width=300, placeholder_text="Optional; blank = first tab")
        self.worksheet_entry.pack(side="left", fill="x", expand=True)

        panel = ctk.CTkFrame(tab, fg_color="#1e2b34", corner_radius=10)
        panel.pack(fill="x", expand=False, padx=10, pady=(8, 8))

        ctk.CTkLabel(
            panel,
            text="This tool will read the sheet, append only unique rows to SQLite, then write c3_id and date_uploaded back to the sheet.",
            text_color="#ffffff",
            wraplength=430,
            justify="left",
        ).pack(anchor="w", padx=12, pady=(10, 4))

        ctk.CTkLabel(
            panel,
            text="Required nonblank fields: OPT-OUT_MEDIUM and OPT-OUT_CONTACT",
            text_color="#cbd5e1",
            wraplength=430,
            justify="left",
        ).pack(anchor="w", padx=12, pady=(0, 10))

        self.import_btn = ctk.CTkButton(
            tab,
            text="Read Sheet & Append to DB",
            fg_color=self.ACCENT,
            hover_color=self.ACCENT_HOVER,
            command=self.start_import,
        )
        self.import_btn.pack(pady=(8, 12), padx=10)

    def _log_startup_info(self):
        self._log("[READY] Paste a Google Sheet link, then click Read Sheet & Append to DB.")
        self._log(f"[GOOGLE] Expected service account file: {get_service_account_path()}")
        self._log("[GOOGLE] Make sure the Google Sheet is shared with the service account email.")
        self._log("")

    def _log(self, text: str):
        def _append():
            self.log_box.configure(state="normal")
            self.log_box.insert("end", text + "\n")
            self.log_box.see("end")
            self.log_box.configure(state="disabled")
        self.after(0, _append)

    def _divider(self):
        self._log("- - - - - - - - - - - - - - - - - - - - - - - - - - -")

    def progress_callback(self, fraction, msg=None):
        fraction = max(0.0, min(1.0, float(fraction)))
        percent = int(fraction * 100)

        self.progress.set(fraction)
        self.progress_label.configure(text=f"{percent}%")

        if msg:
            self._log(msg)

        self.update_idletasks()

    def _ui_error(self, title: str, msg: str):
        self.after(0, lambda m=msg: messagebox.showerror(title, m))

    def start_import(self):
        self._divider()
        sheet_url = self.sheet_url_entry.get().strip()
        worksheet_name = self.worksheet_entry.get().strip()

        if not sheet_url:
            messagebox.showwarning("Missing input", "Please paste the Google Sheet link.")
            return

        db_path, copied_from, mode = get_daily_db_path(TOOL_PREFIX)
        self._log(f"[DB] Using daily DB: {db_path}")
        if mode == "copied":
            self._log(f"[DB] Copied base DB: {copied_from}")
        elif mode == "existing":
            self._log("[DB] Today's DB already exists. Continuing append...")
        else:
            self._log("[DB] No base DB found. Starting a NEW DB for today.")

        self.import_btn.configure(state="disabled")
        self.sheet_url_entry.configure(state="disabled")
        self.worksheet_entry.configure(state="disabled")
        self.progress_callback(0, "Initializing C3 import workflow...")

        threading.Thread(
            target=self._import_worker,
            args=(db_path, sheet_url, worksheet_name or None),
            daemon=True,
        ).start()

    def _import_worker(self, db_path, sheet_url, worksheet_name):
        try:
            self.progress_callback(0, "[GOOGLE] Connecting to Google Sheet...")
            spreadsheet, worksheet, records = read_sheet_records(sheet_url, worksheet_name)
            actual_worksheet_name = worksheet.title
            self._log(f"[GOOGLE] Spreadsheet: {spreadsheet.title}")
            self._log(f"[GOOGLE] Worksheet: {actual_worksheet_name}")
            self._log(f"[GOOGLE] Rows read from sheet: {len(records):,}")

            if not records:
                self._log("[SKIP] No data rows found after the header.")
                self.after(0, lambda: messagebox.showinfo("No rows", "No data rows found after the header."))
                return

            self.progress_callback(0, "[CLEAN] Validating columns and preparing rows...")
            prepared = prepare_sheet_records(records)
            self._log(f"[CLEAN] Original data rows: {prepared.original_row_count:,}")
            self._log(f"[CLEAN] Rows ready for DB check: {len(prepared.rows):,}")
            self._log(f"[CLEAN] Rows skipped before DB check: {len(prepared.skipped):,}")

            conn = connect_sqlite(db_path)
            try:
                self.progress_callback(0, "[DB] Ensuring C3 table exists...")
                ensure_c3_table(conn, TABLE_NAME)

                self.progress_callback(0, "[DB] Checking duplicates and inserting unique rows...")
                stats = insert_unique_c3_rows(
                    conn,
                    TABLE_NAME,
                    prepared.rows,
                    sheet_url=sheet_url,
                    worksheet_name=actual_worksheet_name,
                    progress_callback=lambda frac: self.progress_callback(frac),
                )
            finally:
                conn.close()

            self._log(f"[DB] Inserted new unique rows: {stats['inserted_count']:,}")
            self._log(f"[DB] Existing/duplicate rows detected: {stats['duplicate_count']:,}")

            audit_rows = prepared.skipped + stats["duplicates"]
            audit_log_path = write_audit_log(
                audit_rows,
                source_sheet_url=sheet_url,
            )
            if audit_log_path:
                self._log(f"[AUDIT] Detailed skipped/duplicate log saved to: {audit_log_path}")
            else:
                self._log("[AUDIT] No skipped/duplicate rows this run. No CSV audit log created.")

            marker_rows = stats["inserted"] + [
                {
                    "source_row_number": d["source_row_number"],
                    "c3_id": d["c3_id"],
                    "date_uploaded": d["date_uploaded"],
                }
                for d in stats["duplicates"]
            ]

            self.progress_callback(0, "[GOOGLE] Writing c3_id/date_uploaded markers back to Google Sheet...")
            marked_count = update_sheet_markers(worksheet, marker_rows)
            self._log(f"[GOOGLE] Rows marked in sheet: {marked_count:,}")

            self.progress_callback(0, "[CSV] Generating OPT-OUT_MEDIUM CSV exports...")
            export_paths = generate_opt_out_medium_csvs(db_path)

            if export_paths:
                for group, path in export_paths.items():
                    self._log(f"[CSV] {group.title()} export saved to: {path}")
            else:
                self._log("[CSV] No OPT-OUT_MEDIUM export files created.")
                
            self._log(f"[DONE] Daily DB updated: {os.path.basename(db_path)} -> table '{TABLE_NAME}'")
            self._log(f"[DONE] Total inserted this run: {stats['inserted_count']:,}")
            self._log(f"[DONE] Total invalid/blank skipped this run: {len(prepared.skipped):,}")
            self._log(f"[DONE] Total duplicate skipped this run: {stats['duplicate_count']:,}")

            self.after(
                0,
                lambda: messagebox.showinfo(
                    "Success",
                    f"Imported into:\n{db_path}\n\n"
                    f"Table: {TABLE_NAME}\n"
                    f"Inserted: {stats['inserted_count']:,}\n"
                    f"Duplicates/existing: {stats['duplicate_count']:,}\n"
                    f"Invalid/blank skipped: {len(prepared.skipped):,}\n"
                    f"Rows marked in sheet: {marked_count:,}\n"
                    f"Audit CSV: {audit_log_path or 'none'}\n"
                    f"OPT-OUT CSV exports: {len(export_paths)} file(s)",
                ),
            )

        except Exception as e:
            err_msg = str(e)
            self._log(f"[ERROR] {err_msg}")
            self._ui_error("Error", err_msg)

        finally:
            self.after(0, lambda: self.import_btn.configure(state="normal"))
            self.after(0, lambda: self.sheet_url_entry.configure(state="normal"))
            self.after(0, lambda: self.worksheet_entry.configure(state="normal"))
            self._divider()
            self.progress_callback(0, "Waiting for action...")


if __name__ == "__main__":
    app = C3SheetImporterApp()
    app.mainloop()
