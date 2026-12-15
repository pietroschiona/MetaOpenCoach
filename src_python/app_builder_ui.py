"""MetaOpenCoach desktop builder.

The Tk window stays on the main thread. Generation runs in a worker thread
that only pushes events into ``queue.Queue``; the main thread polls it with
``after(100)`` and touches every widget. Pure rules live in ``builder_logic``
and are unit-tested without a display.
"""

import os
import queue
import shutil
import subprocess
import sys
import threading

import customtkinter as ctk
from tkinter import filedialog, messagebox

import builder_logic as logic
import ui_theme

# ---------------------------------------------------------------------------
# LOCALIZATION - UI strings (EN / IT), ASCII only (client requirement)
# ---------------------------------------------------------------------------
STRINGS = {
    "EN": {
        "language": "Language",
        "title": "App Batch Generator",
        "title_bar": "MetaOpenCoach - Backend & App Builder",
        "app_name_label": "Application name",
        "app_name_placeholder": "e.g. MyCalisthenicsApp",
        "app_name_desc": "Required. It becomes the output folder and the app title.",
        "warn_no_app_name": "Application name is required.",
        "warn_folder_exists": "A folder named '{}' already exists; a numbered suffix will be used.",
        "card_identity": "Sport & Identity",
        "sport_placeholder": "Sport name (e.g. MMA)",
        "warn_no_sport": "Sport name is required.",
        "warn_no_file": "Choose a reference document first.",
        "content_language_field": "Content language",
        "load_doc": "Choose file",
        "no_file": "No file selected",
        "doc_dialog_title": "Select reference document (PDF, DOCX, MD, TXT)",
        "doc_filter_docs": "Documents",
        "doc_filter_pdf": "PDF",
        "doc_filter_word": "Word",
        "doc_filter_md": "Markdown",
        "doc_filter_txt": "Text",
        "doc_filter_all": "All files",
        "invalid_doc": "Unsupported file. Use PDF, DOCX, MD or TXT.",
        "card_ai": "AI Engine",
        "provider_field": "Provider",
        "model_field": "Model",
        "model_manual": "Manual entry...",
        "api_key_field": "API key",
        "api_key_placeholder": "Optional for local models",
        "base_url_field": "Base URL",
        "base_url_placeholder": "https://example.com/v1",
        "invalid_url": "Enter a valid http(s) URL.",
        "advanced": "Advanced options",
        "ai_temp": "Model creativity",
        "tooltip_temp": "0-1. Higher is more creative, lower is more deterministic.",
        "temp_error": "Enter a number between 0 and 1.",
        "ai_label": "Generate with AI",
        "manual_label": "I write it",
        "system_prompt_title": "Personality & tone",
        "system_prompt_desc": "Voice and character of the coach.",
        "profile_questions_title": "Onboarding questions",
        "profile_questions_desc": "What to ask the athlete at first login.",
        "clients_profile_questions_title": "Advanced client profile",
        "clients_profile_questions_desc": "Specific data for technical monitoring.",
        "personalized_context_title": "Base knowledge",
        "personalized_context_desc": "Background from the reference documents.",
        "button_logic_title": "Quick-action buttons",
        "button_logic_desc": "Automations for the quick-action buttons.",
        "variables_title": "Data to extract",
        "variables_desc": "Structured metrics for tracking.",
        "metrics_title": "Progress data",
        "metrics_desc": "Dynamic fields for progress charts.",
        "card_goal": "Primary goal",
        "primary_goal_title": "Primary goal (tracking %)",
        "primary_goal_desc": "Key of the numeric goal (e.g. weight or pullups).",
        "goal_placeholder": "e.g. weight",
        "card_export": "Export",
        "os_field": "Target system",
        "add_queue": "Add to queue",
        "btn_update": "Update queue item",
        "btn_cancel_edit": "Cancel edit",
        "card_queue": "Work queue",
        "queue_empty": "Queue is empty.",
        "btn_edit": "Edit",
        "btn_remove": "Remove",
        "confirm_remove_title": "Remove item",
        "confirm_remove_msg": "Remove '{}' from the queue?",
        "card_control": "Control panel",
        "btn_start": "START",
        "btn_stop": "STOP ALL",
        "progress_label": "{} of {}",
        "card_logs": "Logs & details",
        "show_logs": "Show technical logs",
        "batch_started": "BATCH STARTED",
        "batch_done": "BATCH FINISHED. {} OK - {} errors",
        "batch_cancelled": "BATCH CANCELLED BY USER.",
        "processing_start": "Processing: {}",
        "base_document": "Reference document: {}",
        "app_done": "{} - completed.",
        "app_error": "{} - generation failed.",
        "app_cancelled": "{} - stopped.",
        "manual_injection": "Manual content for '{}'.",
        "interrupted_title": "Interrupted",
        "interrupted_msg": "Batch stopped. The running process was terminated and the queue cleared.",
        "completed_title": "Batch completed",
        "failed_title": "Completed with errors",
        "failed_items": "Failed items:",
        "stopping": "Stopping...",
        "interrupt_log": "Interruption requested. Stopping the running process...",
        "worker_stuck": "The worker did not stop in time; controls stay locked until it exits.",
        "editing_loaded": "Item loaded for editing. Confirm with 'Update queue item'.",
        "editing_updated": "Queue item updated.",
        "add_success": "Added: {} ({})",
        "folder_exists": "Output folder already exists; a numbered suffix will be used.",
        "confirm_stop_title": "Stop batch",
        "confirm_stop_msg": "Stop the running batch and clear the queue?",
        "confirm_close_title": "Close while running",
        "confirm_close_msg": "A batch is running. Stop it and close?",
        "open_folder": "Open folder",
        "run_app": "Run app",
        "no_artifact": "No executable artifact was found for this app.",
        "open_failed": "Could not open: {}",
        "launch_failed": "Could not start: {}",
        "results_title": "Generated apps",
        "results_hint": "Open the output folder or run the built app.",
        "close": "Close",
        "status_ready": "Ready.",
        "dialog_warning": "Warning",
        "dialog_error": "Error",
        "dialog_processing": "Processing",
        "queue_empty_title": "Queue empty",
        "warn_queue_empty": "Add at least one app to the queue before starting.",
        "batch_in_progress": "A batch is already running.",
        "generating": "Generating...",
    },
    "IT": {
        "language": "Lingua",
        "title": "Generatore App Batch",
        "title_bar": "MetaOpenCoach - Backend & App Builder",
        "app_name_label": "Nome applicazione",
        "app_name_placeholder": "Es: MenteD",
        "app_name_desc": "Obbligatorio. Diventa la cartella di output e il titolo dell'app.",
        "warn_no_app_name": "Il nome dell'applicazione e' obbligatorio.",
        "warn_folder_exists": "Esiste gia' una cartella '{}'; verra' usato un suffisso numerico.",
        "card_identity": "Sport e identita'",
        "sport_placeholder": "Nome dello sport (es. MMA)",
        "warn_no_sport": "Il nome dello sport e' obbligatorio.",
        "warn_no_file": "Scegli prima un documento di riferimento.",
        "content_language_field": "Lingua dei contenuti",
        "load_doc": "Scegli file",
        "no_file": "Nessun file selezionato",
        "doc_dialog_title": "Seleziona documento di riferimento (PDF, DOCX, MD, TXT)",
        "doc_filter_docs": "Documenti",
        "doc_filter_pdf": "PDF",
        "doc_filter_word": "Word",
        "doc_filter_md": "Markdown",
        "doc_filter_txt": "Testo",
        "doc_filter_all": "Tutti i file",
        "invalid_doc": "File non supportato. Usa PDF, DOCX, MD o TXT.",
        "card_ai": "Motore AI",
        "provider_field": "Fornitore",
        "model_field": "Modello",
        "model_manual": "Inserimento manuale...",
        "api_key_field": "Chiave API",
        "api_key_placeholder": "Opzionale per modelli locali",
        "base_url_field": "URL di base",
        "base_url_placeholder": "https://esempio.com/v1",
        "invalid_url": "Inserisci un URL http(s) valido.",
        "advanced": "Opzioni avanzate",
        "ai_temp": "Creativita' del modello",
        "tooltip_temp": "0-1. Piu' alto = piu' creativo, piu' basso = deterministico.",
        "temp_error": "Inserisci un numero tra 0 e 1.",
        "ai_label": "Genera con AI",
        "manual_label": "Scrivo io",
        "system_prompt_title": "Personalita' e tono",
        "system_prompt_desc": "Voce e carattere del coach.",
        "profile_questions_title": "Domande di onboarding",
        "profile_questions_desc": "Cosa chiedere all'atleta al primo accesso.",
        "clients_profile_questions_title": "Profilo cliente avanzato",
        "clients_profile_questions_desc": "Dati specifici per il monitoraggio tecnico.",
        "personalized_context_title": "Conoscenze di base",
        "personalized_context_desc": "Contesto dai documenti di riferimento.",
        "button_logic_title": "Bottoni di azione rapida",
        "button_logic_desc": "Automazioni per i bottoni di azione rapida.",
        "variables_title": "Dati da estrarre",
        "variables_desc": "Metriche strutturate per il tracking.",
        "metrics_title": "Dati di progresso",
        "metrics_desc": "Campi dinamici per i grafici di progresso.",
        "card_goal": "Obiettivo primario",
        "primary_goal_title": "Obiettivo primario (tracciamento %)",
        "primary_goal_desc": "Chiave dell'obiettivo numerico (es. weight o pullups).",
        "goal_placeholder": "Es: weight",
        "card_export": "Esportazione",
        "os_field": "Sistema di destinazione",
        "add_queue": "Aggiungi alla coda",
        "btn_update": "Aggiorna elemento",
        "btn_cancel_edit": "Annulla modifica",
        "card_queue": "Coda di lavoro",
        "queue_empty": "Coda vuota.",
        "btn_edit": "Modifica",
        "btn_remove": "Rimuovi",
        "confirm_remove_title": "Rimuovi elemento",
        "confirm_remove_msg": "Rimuovere '{}' dalla coda?",
        "card_control": "Pannello di controllo",
        "btn_start": "AVVIA",
        "btn_stop": "INTERROMPI TUTTO",
        "progress_label": "{} di {}",
        "card_logs": "Log e dettagli",
        "show_logs": "Mostra log tecnici",
        "batch_started": "AVVIO PROCESSO BATCH",
        "batch_done": "BATCH TERMINATO. {} OK - {} errori",
        "batch_cancelled": "ELABORAZIONE BATCH ANNULLATA DALL'UTENTE.",
        "processing_start": "Elaborazione: {}",
        "base_document": "Documento di riferimento: {}",
        "app_done": "{} - completata.",
        "app_error": "{} - generazione fallita.",
        "app_cancelled": "{} - interrotta.",
        "manual_injection": "Contenuto manuale per '{}'.",
        "interrupted_title": "Interrotto",
        "interrupted_msg": "Batch interrotto. Il processo in corso e' stato terminato e la coda svuotata.",
        "completed_title": "Batch completato",
        "failed_title": "Completato con errori",
        "failed_items": "Elementi falliti:",
        "stopping": "Interrompendo...",
        "interrupt_log": "Interruzione richiesta. Termino il processo in corso...",
        "worker_stuck": "Il worker non si e' fermato in tempo; i controlli restano bloccati finche' non esce.",
        "editing_loaded": "Elemento caricato per la modifica. Conferma con 'Aggiorna elemento'.",
        "editing_updated": "Elemento della coda aggiornato.",
        "add_success": "Aggiunto: {} ({})",
        "folder_exists": "La cartella di output esiste gia'; verra' usato un suffisso numerico.",
        "confirm_stop_title": "Interrompi batch",
        "confirm_stop_msg": "Interrompere il batch in corso e svuotare la coda?",
        "confirm_close_title": "Chiusura durante il batch",
        "confirm_close_msg": "Un batch e' in corso. Interromperlo e chiudere?",
        "open_folder": "Apri cartella",
        "run_app": "Avvia app",
        "no_artifact": "Nessun eseguibile trovato per questa app.",
        "open_failed": "Impossibile aprire: {}",
        "launch_failed": "Impossibile avviare: {}",
        "results_title": "App generate",
        "results_hint": "Apri la cartella di output o avvia l'app compilata.",
        "close": "Chiudi",
        "status_ready": "Pronto.",
        "dialog_warning": "Attenzione",
        "dialog_error": "Errore",
        "dialog_processing": "In elaborazione",
        "queue_empty_title": "Coda vuota",
        "warn_queue_empty": "Aggiungi almeno un'app alla coda prima di avviare.",
        "batch_in_progress": "Un processo batch e' gia' in corso.",
        "generating": "Generazione...",
    },
}

_MODEL_IDS = [
    "qwen3.5-2b",
    "gemini-2.1-pro",
    "gemini-2.1-flash",
    "gpt-4o",
    "gpt-4o-mini",
    "claude-3-5-sonnet-latest",
    "llama3.1",
    "Mistral",
]

_DEFAULT_CONTENTS = {
    "system_prompt": (
        'APP_NAME = "IronMaster Pro"\n'
        'SYSTEM_PROMPT = """\n'
        "You are an elite Calisthenics coach. Focus on progressive overload, Front Lever, Planche, and Muscle-up.\n"
        "Goal: perfect form and explosive strength. Every session must include scapular activation and core work.\n"
        "Always sign as - {APP_NAME}.\n"
        '"""'
    ),
    "profile_questions": (
        "[\n"
        '  {"id": "weight", "label": "Body Weight (kg)", "type": "number", "required": true},\n'
        '  {"id": "max_pullups", "label": "Max Pull-ups (Strict)", "type": "number", "required": true},\n'
        '  {"id": "max_dips", "label": "Max Dips (Strict)", "type": "number", "required": true},\n'
        '  {"id": "pl_lean_hold", "label": "Planche Lean Hold (sec)", "type": "number", "required": false}\n'
        "]"
    ),
    "clients_profile_questions": (
        "[\n"
        '  {"id": "target_weight", "label": "Target Weight (kg)", "type": "number", "required": true},\n'
        '  {"id": "target_muscleup", "label": "Target Muscle-up (Reps)", "type": "number", "required": true},\n'
        '  {"id": "target_planche", "label": "Target Planche Hold (sec)", "type": "number", "required": true}\n'
        "]"
    ),
    "personalized_context": (
        "Context for Calisthenics athlete:\n\n"
        "- Focus on wrist and shoulder joint mobility\n"
        "- Injury screening: epicondylitis, rotator cuff\n"
        "- Equipment: high parallettes, bar, rings, loop bands"
    ),
    "button_logic": (
        'PROMPT_BUTTONS_LOGIC = """\n'
        '// Button 1: "Skill Progression" -> Generate micro-cycle to unlock Planche/Front Lever\n'
        '// Button 2: "Max Test" -> RPE analysis and suggest new loads/reps\n'
        '// Button 3: "Mobility Protocol" -> Specific routine for injury prevention\n'
        '"""'
    ),
    "variables": (
        "[\n"
        '  {"name": "current_weight", "description": "Current weight", "type": "number"},\n'
        '  {"name": "pullups_done", "description": "Pull-ups done", "type": "number"}\n'
        "]"
    ),
    "metrics": (
        '    <div class="form-group">\n'
        '        <label for="current-weight">Current Weight (kg)</label>\n'
        '        <input type="number" id="current-weight" class="form-control" step="0.1" placeholder="Ex: 75.5">\n'
        "    </div>\n"
        '    <div class="form-group">\n'
        '        <label for="pullups-max">Current Max Pull-ups</label>\n'
        '        <input type="number" id="pullups-max" class="form-control" step="1" placeholder="Ex: 15">\n'
        "    </div>\n"
        '    <div class="form-group">\n'
        '        <label for="stress-level">Stress Level (1-10)</label>\n'
        '        <input type="number" id="stress-level" class="form-control" min="1" max="10" placeholder="1=min, 10=max">\n'
        "    </div>"
    ),
}


class ToolTip:
    """Small hover label. Anchored to widget coordinates, never to bbox()."""

    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tooltip_window = None
        self.widget.bind("<Enter>", self.enter)
        self.widget.bind("<Leave>", self.leave)

    def enter(self, event=None):
        self.leave()
        try:
            x = self.widget.winfo_rootx() + 10
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
            self.tooltip_window = tw = ctk.CTkToplevel(self.widget)
            tw.wm_overrideredirect(True)
            tw.wm_geometry(f"+{x}+{y}")
            ctk.CTkLabel(
                tw,
                text=self.text,
                justify="left",
                fg_color=ui_theme.color("raised"),
                text_color=ui_theme.color("ink"),
                corner_radius=6,
                padx=10,
                pady=10,
            ).pack()
        except Exception:
            self.leave()

    def leave(self, event=None):
        if self.tooltip_window:
            try:
                self.tooltip_window.destroy()
            except Exception:
                pass
            self.tooltip_window = None


class Card(ctk.CTkFrame):
    def __init__(self, master, title, **kwargs):
        super().__init__(
            master, fg_color=ui_theme.color("surface"), corner_radius=10, **kwargs
        )
        self.title_label = None
        if title:
            lbl = ctk.CTkLabel(self, text=title, font=ui_theme.font(16, "bold"))
            lbl.pack(anchor="w", padx=15, pady=(15, 5))
            self.title_label = lbl
        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(fill="both", expand=True, padx=15, pady=(0, 15))


# --- PATH CONFIGURATION ---
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_INPUT_DIR = os.path.join(BASE_DIR, "data_input")
ORCHESTRATORE_PATH = os.path.join(BASE_DIR, "src_python", "orchestrator.py")

# Layout and Theme
ui_theme.apply_theme()

class AppBuilderUI(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.lang = ctk.StringVar(value="IT")
        self._render_lang = "IT"
        self.title(STRINGS["IT"]["title_bar"])

        screen_w = self.winfo_screenwidth()
        screen_h = self.winfo_screenheight()
        width, height = logic.compute_window_geometry(screen_w, screen_h)
        x = max(0, (screen_w - width) // 2)
        y = max(0, (screen_h - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.minsize(min(1000, width), min(700, height))

        self.selected_file_path = None
        self.generation_queue = []
        self.is_processing = False
        self.is_cancelled = False
        # True after a STOP timeout: the worker may still be alive, so the UI
        # must not look idle and must not accept a new batch.
        self._blocked = False
        self.app_name_var = ctk.StringVar()
        self.current_process = None
        self._worker_thread = None
        self._start_lock = threading.Lock()
        self._queue_lock = threading.Lock()
        self._events = queue.Queue()
        self._poll_after_id = None
        self._closing = False
        self._editing_index = None
        self._batch_guard = logic.BatchGuard()
        self._progress_total = 0
        self._progress_done = 0
        self._results_window = None

        # module_id -> internal mode ("auto" | "manual")
        self._module_internal = {}
        self._module_mode = {}
        self._module_textbox = {}
        self._module_cards = {}
        self._module_card_desc_labels = {}
        self._module_seg = {}

        self._create_widgets()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll_after_id = self.after(100, self._poll_events)

    # ------------------------------------------------------------------
    # Strings
    # ------------------------------------------------------------------

    def _S(self, key):
        return STRINGS[self.lang.get()][key]

    # ------------------------------------------------------------------
    # God-mode module cards
    # ------------------------------------------------------------------

    def _build_module_card(
        self,
        parent,
        module_id: str,
        title: str,
        description: str,
        default_content: str,
        textbox_height: int = 160,
    ) -> Card:
        card = Card(parent, title)

        desc_lbl = ctk.CTkLabel(
            card.content,
            text=description,
            font=ui_theme.font(12),
            text_color=ui_theme.color("ink_3"),
        )
        desc_lbl.pack(anchor="w", pady=(0, 8))

        mode_var = ctk.StringVar(value=self._S("ai_label"))
        self._module_mode[module_id] = mode_var
        self._module_internal[module_id] = "auto"

        seg = ctk.CTkSegmentedButton(
            card.content,
            values=[self._S("ai_label"), self._S("manual_label")],
            variable=mode_var,
            command=lambda val, mid=module_id: self._on_module_mode_changed(mid, val),
        )
        seg.pack(fill="x", pady=(0, 10))
        self._module_seg[module_id] = seg

        tb = ctk.CTkTextbox(card.content, height=textbox_height, font=ui_theme.font(12))
        tb.insert("1.0", default_content)
        tb.pack_forget()
        self._module_textbox[module_id] = tb

        self._module_cards[module_id] = card
        self._module_card_desc_labels[module_id] = desc_lbl
        return card

    def _on_module_mode_changed(self, module_id: str, value: str) -> None:
        internal = "manual" if value == self._S("manual_label") else "auto"
        self._set_module_mode(module_id, internal)

    def _set_module_mode(self, module_id: str, internal: str) -> None:
        internal = "manual" if internal == "manual" else "auto"
        self._module_internal[module_id] = internal
        self._module_seg[module_id].set(
            self._S("manual_label") if internal == "manual" else self._S("ai_label")
        )
        tb = self._module_textbox[module_id]
        if internal == "manual":
            tb.pack(fill="both", expand=True, pady=(0, 10))
        else:
            tb.pack_forget()

    def _is_manual(self, module_id: str) -> bool:
        return self._module_internal.get(module_id) == "manual"

    def _get_module_content(self, module_id: str) -> str:
        if self._is_manual(module_id):
            return self._module_textbox[module_id].get("1.0", "end").strip()
        return ""

    # ------------------------------------------------------------------
    # Widget construction
    # ------------------------------------------------------------------

    def _create_widgets(self):
        S = STRINGS[self.lang.get()]

        lang_frame = ctk.CTkFrame(self, fg_color="transparent")
        lang_frame.pack(anchor="ne", padx=15, pady=5)
        self.lbl_language = ctk.CTkLabel(
            lang_frame, text=S["language"], font=ui_theme.font(13)
        )
        self.lbl_language.pack(side="left", padx=4)
        ctk.CTkOptionMenu(
            lang_frame,
            values=["IT", "EN"],
            variable=self.lang,
            width=70,
            command=lambda _: self.refresh_ui_strings(),
        ).pack(side="left")

        self.main_grid = ctk.CTkFrame(self, fg_color="transparent")
        self.main_grid.pack(fill="both", expand=True, padx=20, pady=10)
        self.main_grid.rowconfigure(0, weight=1)
        self.main_grid.columnconfigure(0, weight=45)
        self.main_grid.columnconfigure(1, weight=55)

        self.left_col = ctk.CTkScrollableFrame(self.main_grid, fg_color="transparent")
        self.left_col.grid(row=0, column=0, sticky="nsew", padx=(0, 10))

        self.lbl_title = ctk.CTkLabel(
            self.left_col, text=S["title"], font=ui_theme.font(24, "bold")
        )
        self.lbl_title.pack(pady=(10, 20))

        # App settings
        self.c_app_settings = Card(self.left_col, S["app_name_label"])
        self.c_app_settings.pack(fill="x", pady=(0, 15))
        self.entry_app_name = ctk.CTkEntry(
            self.c_app_settings.content,
            placeholder_text=S["app_name_placeholder"],
            textvariable=self.app_name_var,
        )
        self.entry_app_name.pack(fill="x", pady=(0, 5))
        self.lbl_app_name_desc = ctk.CTkLabel(
            self.c_app_settings.content,
            text=S["app_name_desc"],
            font=ui_theme.font(12),
            text_color=ui_theme.color("ink_3"),
            justify="left",
        )
        self.lbl_app_name_desc.pack(anchor="w")

        # Coach identity
        self.c_identity = Card(self.left_col, S["card_identity"])
        self.c_identity.pack(fill="x", pady=(0, 15))
        self.entry_sport = ctk.CTkEntry(
            self.c_identity.content, placeholder_text=S["sport_placeholder"]
        )
        self.entry_sport.pack(fill="x", pady=(0, 10))

        self.lbl_content_lang = ctk.CTkLabel(
            self.c_identity.content,
            text=S["content_language_field"],
            font=ui_theme.font(12),
        )
        self.lbl_content_lang.pack(anchor="w")
        self.combo_lang = ctk.CTkComboBox(
            self.c_identity.content,
            values=["Italiano", "English", "Espanol", "Francais", "Deutsch"],
            state="readonly",
        )
        self.combo_lang.set("Italiano")
        self.combo_lang.pack(fill="x", pady=(0, 10))

        btn_frame = ctk.CTkFrame(self.c_identity.content, fg_color="transparent")
        btn_frame.pack(fill="x")
        self.btn_select_file = ctk.CTkButton(
            btn_frame, text=S["load_doc"], command=self.select_file, height=35
        )
        self.btn_select_file.pack(side="left")
        self.lbl_selected_file = ctk.CTkLabel(btn_frame, text=S["no_file"])
        self.lbl_selected_file.pack(side="left", padx=10)

        # AI engine
        self.c_ai = Card(self.left_col, S["card_ai"])
        self.c_ai.pack(fill="x", pady=(0, 15))

        self.lbl_provider = ctk.CTkLabel(
            self.c_ai.content, text=S["provider_field"], font=ui_theme.font(12)
        )
        self.lbl_provider.pack(anchor="w")
        self.combo_url = ctk.CTkComboBox(
            self.c_ai.content,
            values=[logic.provider_label(k, "IT") for k in logic.PROVIDER_LABELS["IT"]],
            state="readonly",
            command=lambda _: self._on_provider_changed(),
        )
        self.combo_url.set(logic.provider_label("lmstudio", "IT"))
        self.combo_url.pack(fill="x", pady=(0, 10))

        self.manual_url_frame = ctk.CTkFrame(
            self.c_ai.content, fg_color="transparent"
        )
        self.lbl_base_url = ctk.CTkLabel(
            self.manual_url_frame, text=S["base_url_field"], font=ui_theme.font(12)
        )
        self.lbl_base_url.pack(anchor="w")
        self.entry_manual_url = ctk.CTkEntry(
            self.manual_url_frame, placeholder_text=S["base_url_placeholder"]
        )
        self.entry_manual_url.pack(fill="x")
        self.lbl_url_error = ctk.CTkLabel(
            self.manual_url_frame,
            text=S["invalid_url"],
            font=ui_theme.font(12),
            text_color=ui_theme.color("danger"),
        )
        # packed only when the validation fails

        self.lbl_model = ctk.CTkLabel(
            self.c_ai.content, text=S["model_field"], font=ui_theme.font(12)
        )
        self.lbl_model.pack(anchor="w")
        self.combo_model = ctk.CTkComboBox(
            self.c_ai.content,
            values=_MODEL_IDS + [S["model_manual"]],
        )
        self.combo_model.set("qwen3.5-2b")
        self.combo_model.pack(fill="x", pady=(0, 10))

        self.lbl_api_key = ctk.CTkLabel(
            self.c_ai.content, text=S["api_key_field"], font=ui_theme.font(12)
        )
        self.lbl_api_key.pack(anchor="w")
        self.entry_key = ctk.CTkEntry(
            self.c_ai.content, show="*", placeholder_text=S["api_key_placeholder"]
        )
        self.entry_key.pack(fill="x", pady=(0, 10))

        self.lbl_adv = ctk.CTkLabel(
            self.c_ai.content, text=S["advanced"], font=ui_theme.font(12, "bold")
        )
        self.lbl_adv.pack(anchor="w")

        adv_frame = ctk.CTkFrame(self.c_ai.content, fg_color="transparent")
        adv_frame.pack(fill="x", pady=(0, 5))
        self.lbl_temp = ctk.CTkLabel(
            adv_frame, text=S["ai_temp"] + ":", font=ui_theme.font(12)
        )
        self.lbl_temp.pack(side="left", padx=(0, 5))
        self.entry_temp = ctk.CTkEntry(adv_frame, width=60, placeholder_text="0.6")
        self.entry_temp.insert(0, "0.6")
        self.entry_temp.pack(side="left")
        self.tooltip_temp = ToolTip(self.entry_temp, S["tooltip_temp"])
        self.lbl_temp_error = ctk.CTkLabel(
            self.c_ai.content,
            text=S["temp_error"],
            font=ui_theme.font(12),
            text_color=ui_theme.color("danger"),
        )

        # God-mode cards
        for module_id, height in (
            ("system_prompt", 140),
            ("profile_questions", 130),
            ("clients_profile_questions", 130),
            ("personalized_context", 130),
            ("button_logic", 140),
            ("variables", 130),
            ("metrics", 150),
        ):
            self._build_module_card(
                self.left_col,
                module_id=module_id,
                title=S[f"{module_id}_title"],
                description=S[f"{module_id}_desc"],
                default_content=_DEFAULT_CONTENTS[module_id],
                textbox_height=height,
            ).pack(fill="x", pady=(0, 15))

        # Primary goal
        self.c_goal = Card(self.left_col, S["primary_goal_title"])
        self.c_goal.pack(fill="x", pady=(0, 15))
        self.lbl_goal_hint = ctk.CTkLabel(
            self.c_goal.content,
            text=S["primary_goal_desc"],
            font=ui_theme.font(12),
            text_color=ui_theme.color("ink_3"),
        )
        self.lbl_goal_hint.pack(anchor="w", pady=(0, 5))
        self.entry_primary_goal = ctk.CTkEntry(
            self.c_goal.content, placeholder_text=S["goal_placeholder"]
        )
        self.entry_primary_goal.insert(0, "weight")
        self.entry_primary_goal.pack(fill="x")

        # Export
        self.c_export = Card(self.left_col, S["card_export"])
        self.c_export.pack(fill="x", pady=(0, 10))
        self.lbl_os = ctk.CTkLabel(
            self.c_export.content, text=S["os_field"], font=ui_theme.font(12)
        )
        self.lbl_os.pack(anchor="w")
        self.combo_os = ctk.CTkComboBox(
            self.c_export.content,
            values=[logic.os_label(k, "IT") for k in ("windows", "linux", "macos", "all")],
            state="readonly",
        )
        self.combo_os.set(logic.os_label(logic.default_os_key(), "IT"))
        self.combo_os.pack(fill="x", pady=(0, 15))

        self.btn_add_queue = ctk.CTkButton(
            self.c_export.content,
            text=S["add_queue"],
            font=ui_theme.font(16, "bold"),
            height=45,
            fg_color=ui_theme.color("success_fill"),
            hover_color=ui_theme.color("success_fill_hover"),
            command=self.add_to_queue,
            border_width=1,
            border_color=ui_theme.color("line_control"),
        )
        self.btn_add_queue.pack(fill="x")

        self.btn_cancel_edit = ctk.CTkButton(
            self.c_export.content,
            text=S["btn_cancel_edit"],
            font=ui_theme.font(13),
            fg_color="transparent",
            text_color=ui_theme.color("ink_2"),
            hover_color=ui_theme.color("raised"),
            command=self._cancel_edit,
        )

        self.lbl_status = ctk.CTkLabel(
            self.c_export.content,
            text=S["status_ready"],
            font=ui_theme.font(12),
            text_color=ui_theme.color("ink_3"),
            wraplength=420,
            justify="left",
        )
        self.lbl_status.pack(anchor="w", pady=(8, 0))

        # Right column
        self.right_col = ctk.CTkScrollableFrame(self.main_grid, fg_color="transparent")
        self.right_col.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        self.right_col.columnconfigure(0, weight=1)

        self.c_queue = Card(self.right_col, S["card_queue"])
        self.c_queue.pack(fill="x", pady=(0, 15))
        self.queue_frame = ctk.CTkScrollableFrame(
            self.c_queue.content, height=140, fg_color="transparent"
        )
        self.queue_frame.pack(fill="both", expand=True)

        self.c_control = Card(self.right_col, S["card_control"])
        self.c_control.pack(fill="x", pady=(0, 15))
        ctl_frame = ctk.CTkFrame(self.c_control.content, fg_color="transparent")
        ctl_frame.pack(fill="x", expand=True)
        ctl_frame.columnconfigure(0, weight=1)
        ctl_frame.columnconfigure(1, weight=1)

        self.btn_generate = ctk.CTkButton(
            ctl_frame,
            text=S["btn_start"],
            height=55,
            font=ui_theme.font(18, "bold"),
            command=self.start_generation_loop,
        )
        self.btn_generate.grid(row=0, column=0, sticky="ew", padx=(0, 5))

        self.btn_cancel = ctk.CTkButton(
            ctl_frame,
            text=S["btn_stop"],
            height=55,
            font=ui_theme.font(18, "bold"),
            fg_color=ui_theme.color("danger_fill"),
            hover_color=ui_theme.color("danger_fill_hover"),
            state="disabled",
            command=self.cancel_generation,
        )
        ui_theme.set_button_enabled(self.btn_cancel, False, "danger_fill")
        self.btn_cancel.grid(row=0, column=1, sticky="ew", padx=(5, 0))

        progress_frame = ctk.CTkFrame(self.c_control.content, fg_color="transparent")
        progress_frame.pack(fill="x", pady=(12, 0))
        self.progress_bar = ctk.CTkProgressBar(progress_frame)
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x")
        self.lbl_progress = ctk.CTkLabel(
            progress_frame, text=S["progress_label"].format(0, 0), font=ui_theme.font(12)
        )
        self.lbl_progress.pack(anchor="e", pady=(4, 0))

        self.c_logs = Card(self.right_col, S["card_logs"])
        self.c_logs.pack(fill="x", pady=(0, 0))
        switch_frame = ctk.CTkFrame(self.c_logs.content, fg_color="transparent")
        switch_frame.pack(fill="x", pady=(0, 8))
        self.show_logs_var = ctk.BooleanVar(value=True)
        self.switch_logs = ctk.CTkSwitch(
            switch_frame,
            text=S["show_logs"],
            variable=self.show_logs_var,
            command=self.toggle_logs,
        )
        self.switch_logs.pack(side="left")

        self.console_textbox = ctk.CTkTextbox(
            self.c_logs.content, height=400, font=ui_theme.font(12)
        )
        self.console_textbox.pack(fill="both", expand=True)

        self.refresh_ui_strings()

    # ------------------------------------------------------------------
    # Localization refresh
    # ------------------------------------------------------------------

    def refresh_ui_strings(self):
        old_lang = self._render_lang
        new_lang = self.lang.get()
        S = STRINGS[new_lang]

        self.title(S["title_bar"])
        self.lbl_title.configure(text=S["title"])
        self.lbl_language.configure(text=S["language"])

        for card, key in (
            (self.c_identity, "card_identity"),
            (self.c_app_settings, "app_name_label"),
            (self.c_ai, "card_ai"),
            (self.c_goal, "primary_goal_title"),
            (self.c_export, "card_export"),
            (self.c_queue, "card_queue"),
            (self.c_control, "card_control"),
            (self.c_logs, "card_logs"),
        ):
            if card.title_label:
                card.title_label.configure(text=S[key])

        self.btn_generate.configure(text=S["btn_start"])
        self.btn_cancel.configure(text=S["btn_stop"])
        self.btn_add_queue.configure(
            text=S["btn_update"] if self._editing_index is not None else S["add_queue"]
        )
        self.btn_select_file.configure(text=S["load_doc"])
        self.btn_cancel_edit.configure(text=S["btn_cancel_edit"])
        self.switch_logs.configure(text=S["show_logs"])

        self.lbl_adv.configure(text=S["advanced"])
        self.lbl_temp.configure(text=S["ai_temp"] + ":")
        self.lbl_temp_error.configure(text=S["temp_error"])
        self.lbl_url_error.configure(text=S["invalid_url"])
        self.lbl_goal_hint.configure(text=S["primary_goal_desc"])
        self.lbl_app_name_desc.configure(text=S["app_name_desc"])
        self.lbl_content_lang.configure(text=S["content_language_field"])
        self.lbl_provider.configure(text=S["provider_field"])
        self.lbl_model.configure(text=S["model_field"])
        self.lbl_api_key.configure(text=S["api_key_field"])
        self.lbl_base_url.configure(text=S["base_url_field"])
        self.lbl_os.configure(text=S["os_field"])

        self.entry_app_name.configure(placeholder_text=S["app_name_placeholder"])
        self.entry_sport.configure(placeholder_text=S["sport_placeholder"])
        self.entry_key.configure(placeholder_text=S["api_key_placeholder"])
        self.entry_manual_url.configure(placeholder_text=S["base_url_placeholder"])
        self.entry_primary_goal.configure(placeholder_text=S["goal_placeholder"])

        # Provider combo: keep the canonical choice across languages.
        provider_key = logic.canonical_provider(self.combo_url.get(), old_lang)
        self.combo_url.configure(
            values=[logic.provider_label(k, new_lang) for k in logic.PROVIDER_LABELS[new_lang]]
        )
        self.combo_url.set(logic.provider_label(provider_key, new_lang))

        # Model combo: translate only the manual-entry sentinel.
        old_manual_model = STRINGS[old_lang]["model_manual"]
        current_model = self.combo_model.get()
        values = list(_MODEL_IDS)
        if (
            current_model
            and current_model not in (old_manual_model, S["model_manual"])
            and current_model not in _MODEL_IDS
        ):
            values.append(current_model)
        values.append(S["model_manual"])
        self.combo_model.configure(values=values)
        self.combo_model.set(
            S["model_manual"] if current_model == old_manual_model else current_model
        )

        # OS combo
        os_key = logic.canonical_os(self.combo_os.get(), old_lang)
        self.combo_os.configure(
            values=[logic.os_label(k, new_lang) for k in ("windows", "linux", "macos", "all")]
        )
        self.combo_os.set(logic.os_label(os_key, new_lang))

        # Module cards
        for mid in self._module_cards:
            self._module_seg[mid].configure(
                values=[S["ai_label"], S["manual_label"]]
            )
            self._set_module_mode(mid, self._module_internal.get(mid, "auto"))
            card = self._module_cards[mid]
            if card.title_label:
                card.title_label.configure(text=S[f"{mid}_title"])
            self._module_card_desc_labels[mid].configure(text=S[f"{mid}_desc"])

        self.tooltip_temp.text = S["tooltip_temp"]

        if self.is_processing:
            self.btn_generate.configure(text=S["generating"])
        else:
            self.progress_bar.set(
                (self._progress_done / self._progress_total)
                if self._progress_total
                else 0
            )
            self.lbl_progress.configure(
                text=S["progress_label"].format(
                    self._progress_done, self._progress_total
                )
            )

        self._on_provider_changed(show_error=False)
        self.update_queue_ui()
        if self.lbl_status.cget("text") in (
            STRINGS[old_lang]["status_ready"],
            "",
        ):
            self.lbl_status.configure(text=S["status_ready"])

        self._render_lang = new_lang

    # ------------------------------------------------------------------
    # Small UI helpers
    # ------------------------------------------------------------------

    def _on_provider_changed(self, show_error=True):
        key = logic.canonical_provider(self.combo_url.get(), self.lang.get())
        if key == "manual":
            self.manual_url_frame.pack(fill="x", pady=(0, 10))
            if show_error:
                self.entry_manual_url.focus_set()
        else:
            self.manual_url_frame.pack_forget()
            self.lbl_url_error.pack_forget()

    def _set_status(self, text, kind="info"):
        color = {
            "ok": ui_theme.color("success"),
            "error": ui_theme.color("danger"),
            "warning": ui_theme.color("warning"),
        }.get(kind, ui_theme.color("ink_3"))
        self.lbl_status.configure(text=text, text_color=color)

    def _show_invalid(self, label, entry, message):
        label.configure(text=message)
        label.pack(anchor="w", pady=(4, 0))
        entry.focus_set()

    def _hide_invalid(self, label):
        label.pack_forget()

    def toggle_logs(self):
        if self.show_logs_var.get():
            self.console_textbox.pack(fill="both", expand=True)
        else:
            self.console_textbox.pack_forget()

    def select_file(self):
        S = STRINGS[self.lang.get()]
        file_path = filedialog.askopenfilename(
            title=S["doc_dialog_title"],
            filetypes=(
                (S["doc_filter_docs"], "*.pdf *.docx *.md *.txt"),
                (S["doc_filter_pdf"], "*.pdf"),
                (S["doc_filter_word"], "*.docx"),
                (S["doc_filter_md"], "*.md"),
                (S["doc_filter_txt"], "*.txt"),
                (S["doc_filter_all"], "*.*"),
            ),
        )
        if not file_path:
            return
        if not logic.is_supported_document(file_path):
            messagebox.showwarning(S["dialog_warning"], S["invalid_doc"])
            return
        self.selected_file_path = file_path
        self.lbl_selected_file.configure(
            text=f"[OK] {os.path.basename(file_path)}",
            text_color=ui_theme.color("success"),
        )

    def append_log(self, text):
        self.console_textbox.configure(state="normal")
        self.console_textbox.insert("end", text)
        self.console_textbox.see("end")
        self.console_textbox.configure(state="disabled")

    # ------------------------------------------------------------------
    # Queue
    # ------------------------------------------------------------------

    def update_queue_ui(self):
        for widget in self.queue_frame.winfo_children():
            widget.destroy()

        if not self.generation_queue:
            ctk.CTkLabel(
                self.queue_frame,
                text=self._S("queue_empty"),
                text_color=ui_theme.color("ink_3"),
            ).pack(pady=10)
            return

        lang = self.lang.get()
        for index, item in enumerate(self.generation_queue):
            frame = ctk.CTkFrame(
                self.queue_frame, fg_color=ui_theme.color("raised"), corner_radius=5
            )
            frame.pack(fill="x", padx=5, pady=2)

            os_name = logic.os_label(item.settings.get("os_key", "windows"), lang)
            state = logic.state_label(item.state, lang)
            text = (
                f"{index + 1}. {item.app_name} | {item.sport} | "
                f"{os.path.basename(item.doc_path)} | [{state}]"
            )
            ctk.CTkLabel(frame, text=text, anchor="w").pack(
                side="left", padx=10, pady=5
            )

            btn_remove = ctk.CTkButton(
                frame,
                text=self._S("btn_remove"),
                width=80,
                fg_color=ui_theme.color("danger_fill"),
                hover_color=ui_theme.color("danger_fill_hover"),
                command=lambda i=index: self.remove_from_queue(i),
            )
            btn_remove.pack(side="right", padx=5, pady=5)

            btn_edit = ctk.CTkButton(
                frame,
                text=self._S("btn_edit"),
                width=80,
                command=lambda i=index: self.edit_queue_item(i),
            )
            btn_edit.pack(side="right", padx=5, pady=5)

            if self.is_processing:
                btn_edit.configure(state="disabled")
                btn_remove.configure(state="disabled")

    def remove_from_queue(self, index):
        if self.is_processing:
            return
        if not (0 <= index < len(self.generation_queue)):
            return
        item = self.generation_queue[index]
        if not messagebox.askyesno(
            self._S("confirm_remove_title"),
            self._S("confirm_remove_msg").format(item.app_name),
        ):
            return
        with self._queue_lock:
            self.generation_queue.pop(index)
        if self._editing_index == index:
            self._cancel_edit()
        elif self._editing_index is not None and self._editing_index > index:
            self._editing_index -= 1
        self.update_queue_ui()
        self.append_log(f"[REMOVE] {item.app_name}\n")

    def edit_queue_item(self, index):
        if self.is_processing or not (0 <= index < len(self.generation_queue)):
            return
        item = self.generation_queue[index]
        settings = item.settings
        self._editing_index = index

        self.entry_sport.delete(0, "end")
        self.entry_sport.insert(0, item.sport)
        self.app_name_var.set(settings.get("app_name", ""))
        self.combo_lang.set(settings.get("app_language", "Italiano"))

        self.selected_file_path = item.doc_path
        if item.doc_path:
            self.lbl_selected_file.configure(
                text=f"[OK] {os.path.basename(item.doc_path)}",
                text_color=ui_theme.color("success"),
            )

        lang = self.lang.get()
        provider_key = settings.get("provider_key", "lmstudio")
        self.combo_url.set(logic.provider_label(provider_key, lang))
        self._on_provider_changed(show_error=False)
        self.entry_manual_url.delete(0, "end")
        self.entry_manual_url.insert(0, settings.get("manual_url", ""))
        self.entry_key.delete(0, "end")
        self.entry_key.insert(0, settings.get("key", ""))
        self.combo_model.set(settings.get("raw_model", "qwen3.5-2b"))

        os_key = settings.get("os_key", logic.default_os_key())
        self.combo_os.set(logic.os_label(os_key, lang))

        for mid in self._module_internal:
            internal = (settings.get("module_modes") or {}).get(mid, "auto")
            self._set_module_mode(mid, internal)
            content = (settings.get("module_contents") or {}).get(mid)
            if internal == "manual" and content is not None:
                tb = self._module_textbox[mid]
                tb.delete("1.0", "end")
                tb.insert("1.0", content)

        self.entry_temp.delete(0, "end")
        self.entry_temp.insert(0, settings.get("temperature", "0.6"))
        self.entry_primary_goal.delete(0, "end")
        self.entry_primary_goal.insert(0, settings.get("primary_goal", "weight"))

        self.btn_add_queue.configure(text=self._S("btn_update"))
        self.btn_cancel_edit.pack(fill="x", pady=(6, 0))
        self._set_status(self._S("editing_loaded"), "info")
        self.append_log(f"[EDIT] {self._S('editing_loaded')}\n")

    def _cancel_edit(self):
        self._editing_index = None
        self.btn_add_queue.configure(text=self._S("add_queue"))
        self.btn_cancel_edit.pack_forget()
        self._set_status(self._S("status_ready"), "info")

    def _settings_from_form(self):
        lang = self.lang.get()
        S = STRINGS[lang]

        sport_name = self.entry_sport.get().strip()
        if not sport_name:
            messagebox.showwarning(S["dialog_warning"], S["warn_no_sport"])
            return None

        if not self.selected_file_path:
            messagebox.showwarning(S["dialog_warning"], S["warn_no_file"])
            return None

        app_name = self.app_name_var.get().strip()
        if not app_name:
            messagebox.showwarning(S["dialog_warning"], S["warn_no_app_name"])
            return None

        self._hide_invalid(self.lbl_temp_error)
        self._hide_invalid(self.lbl_url_error)
        ok, temperature = logic.parse_temperature(self.entry_temp.get())
        if not ok:
            self._show_invalid(self.lbl_temp_error, self.entry_temp, S["temp_error"])
            return None

        provider_key = logic.canonical_provider(self.combo_url.get(), lang)
        manual_url = ""
        if provider_key == "manual":
            manual_url = self.entry_manual_url.get().strip()
            if not logic.is_valid_base_url(manual_url):
                self._show_invalid(self.lbl_url_error, self.entry_manual_url, S["invalid_url"])
                return None
            url = manual_url
            backend = "openai"
        else:
            url = logic.PROVIDER_URLS.get(provider_key, logic.PROVIDER_URLS["openai"])
            backend = logic.PROVIDER_BACKENDS.get(provider_key, "openai")

        raw_model = self.combo_model.get().strip()
        model = "" if raw_model == S["model_manual"] else raw_model

        os_key = logic.canonical_os(self.combo_os.get(), lang)
        if os_key not in logic.OS_LABELS[lang]:
            os_key = logic.default_os_key()

        module_modes = {mid: self._module_internal[mid] for mid in self._module_internal}
        module_contents = {
            mid: self._module_textbox[mid].get("1.0", "end").strip()
            for mid in self._module_internal
            if self._is_manual(mid)
        }

        return {
            "sport": sport_name,
            "app_name": app_name,
            "provider_key": provider_key,
            "url": url,
            "manual_url": manual_url,
            "key": self.entry_key.get().strip(),
            "raw_model": raw_model,
            "model": model,
            "provider": backend,
            "temperature": f"{temperature:g}",
            "os_key": os_key,
            "app_language": self.combo_lang.get().strip(),
            "module_modes": module_modes,
            "module_contents": module_contents,
            "primary_goal": self.entry_primary_goal.get().strip() or "weight",
            "progress_mode": "manual" if self._is_manual("metrics") else "auto",
            "custom_progress_html": module_contents.get("metrics", ""),
        }

    def add_to_queue(self):
        S = STRINGS[self.lang.get()]
        try:
            settings = self._settings_from_form()
            if settings is None:
                return

            safe_name = logic.sanitize_app_name(settings["app_name"])
            output_path = os.path.join(BASE_DIR, "generated_output", safe_name)
            folder_exists = os.path.exists(output_path)

            if self._editing_index is not None and 0 <= self._editing_index < len(
                self.generation_queue
            ):
                item = self.generation_queue[self._editing_index]
                item.sport = settings["sport"]
                item.doc_path = self.selected_file_path
                item.settings = settings
                item.state = "pending"
                item.output_dir = ""
                item.artifact = ""
                message = S["editing_updated"]
                self._cancel_edit()
            else:
                item = logic.QueueItem(settings["sport"], self.selected_file_path, settings)
                with self._queue_lock:
                    self.generation_queue.append(item)
                message = S["add_success"].format(
                    settings["app_name"],
                    logic.os_label(settings["os_key"], self.lang.get()),
                )

            self.update_queue_ui()
            self.queue_frame.update_idletasks()
            self._set_status(message, "ok")
            self.append_log(f"[OK] {message}\n")
            if folder_exists:
                self.append_log(f"[WARN] {S['folder_exists']}\n")

            # Clear the two mandatory fields only after visible feedback.
            self.entry_sport.delete(0, "end")
            self.app_name_var.set("")
            self.selected_file_path = None
            self.lbl_selected_file.configure(
                text=self._S("no_file"), text_color=ui_theme.color("ink_3")
            )
        except Exception as e:
            messagebox.showerror(S["dialog_error"], f"Queue error: {e}")
            self.append_log(f"[ERR] add_to_queue: {e}\n")

    # ------------------------------------------------------------------
    # Batch control (main thread)
    # ------------------------------------------------------------------

    def start_generation_loop(self):
        S = STRINGS[self.lang.get()]
        if self._editing_index is not None:
            self._cancel_edit()
        with self._start_lock:
            if self.is_processing:
                messagebox.showinfo(S["dialog_processing"], S["batch_in_progress"])
                return
            if not self.generation_queue:
                messagebox.showwarning(S["queue_empty_title"], S["warn_queue_empty"])
                return
            self.is_processing = True
            self.is_cancelled = False
            batch_id = self._batch_guard.start()
            self._progress_total = len(self.generation_queue)
            self._progress_done = 0
            for item in self.generation_queue:
                item.state = "pending"
                item.output_dir = ""
                item.artifact = ""
        ui_theme.set_button_enabled(self.btn_generate, False, "primary_fill")
        self.btn_generate.configure(text=S["generating"])
        ui_theme.set_button_enabled(self.btn_cancel, True, "danger_fill")
        self.btn_cancel.configure(text=S["btn_stop"])
        ui_theme.set_button_enabled(self.btn_add_queue, False, "success_fill")
        self.btn_add_queue.configure(state="disabled")

        self.progress_bar.set(0)
        self.lbl_progress.configure(
            text=S["progress_label"].format(0, self._progress_total)
        )
        self.console_textbox.configure(state="normal")
        self.console_textbox.delete("1.0", "end")
        self.console_textbox.configure(state="disabled")
        self.append_log(f"[RUN] {S['batch_started']}\n")
        self.append_log("=========================================\n")
        self.update_queue_ui()

        self._worker_thread = threading.Thread(
            target=self.process_queue_worker, args=(batch_id,), daemon=True
        )
        self._worker_thread.start()

    def cancel_generation(self):
        if not self.is_processing:
            return
        S = STRINGS[self.lang.get()]
        if not messagebox.askyesno(S["confirm_stop_title"], S["confirm_stop_msg"]):
            return

        self.is_cancelled = True
        batch_id = self._batch_guard.current
        with self._queue_lock:
            self.generation_queue.clear()
        self.update_queue_ui()
        self.append_log(f"[STOP] {S['interrupt_log']}\n")
        self.btn_cancel.configure(text=S["stopping"])
        ui_theme.set_button_enabled(self.btn_cancel, False, "danger_fill")

        process = self.current_process
        if process is not None:
            threading.Thread(
                target=logic.terminate_process_tree,
                args=(process, sys.platform),
                daemon=True,
            ).start()
        self.after(10000, lambda: self._cancel_watchdog(batch_id))

    def _cancel_watchdog(self, batch_id=None):
        if batch_id is not None and not self._batch_guard.is_current(batch_id):
            return
        if not self.is_processing:
            return
        process = self.current_process
        worker = getattr(self, "_worker_thread", None)
        worker_alive = worker is not None and worker.is_alive()
        process_dead = process is None or process.poll() is not None
        if process_dead and not worker_alive:
            # The worker has already exited; its batch_end event will reset the UI.
            return

        # Do not fake idle while the worker is still alive (a copy on a stuck
        # share has no child process at all): late events would write into the
        # next batch's folders. Freeze the UI, invalidate the stuck batch and
        # kill the process tree if there is one, then poll until both are done.
        self.append_log(f"[WARN] {self._S('worker_stuck')}\n")
        self._blocked = True
        self.is_cancelled = True
        self._batch_guard.start()
        ui_theme.set_button_enabled(self.btn_generate, False, "primary_fill")
        self.btn_generate.configure(state="disabled")
        if process is not None and process.poll() is None:
            logic.terminate_process_tree(process, sys.platform)
        self.after(250, lambda: self._recheck_blocked(process))

    def _recheck_blocked(self, process):
        """Leave the blocked state only once process and worker are done."""
        worker = getattr(self, "_worker_thread", None)
        worker_alive = worker is not None and worker.is_alive()
        if (process is not None and process.poll() is None) or worker_alive:
            self.after(250, lambda: self._recheck_blocked(process))
            return
        with self._start_lock:
            self.is_processing = False
            self._blocked = False
        if self.current_process is process:
            self.current_process = None
        self._reset_controls()

    def _on_close(self):
        # A live child must always be shut down before the window is destroyed,
        # even if a previous STOP left is_processing in an odd state.
        if self.is_processing:
            S = STRINGS[self.lang.get()]
            if not messagebox.askyesno(S["confirm_close_title"], S["confirm_close_msg"]):
                return
        self.is_cancelled = True
        process = self.current_process
        if process is not None:
            if not logic.shutdown_process(process, sys.platform):
                self.append_log("[WARN] Process termination timed out before closing.\n")
            self.current_process = None
        self._closing = True
        if self._poll_after_id is not None:
            try:
                self.after_cancel(self._poll_after_id)
            except Exception:
                pass
            self._poll_after_id = None
        self.destroy()

    # ------------------------------------------------------------------
    # Worker thread: no Tk access, only events
    # ------------------------------------------------------------------

    def _emit(self, kind, payload=None):
        self._events.put((kind, payload))

    def process_queue_worker(self, batch_id):
        success_count = 0
        error_count = 0
        results = []
        batch = list(self.generation_queue)
        total = len(batch)
        self._worker_emit(batch_id, "batch_start", {"total": total})

        try:
            for index, item in enumerate(batch):
                if self._batch_cancelled(batch_id):
                    break
                item.state = "running"
                self._worker_emit(
                    batch_id, "item_state",
                    {
                        "index": index,
                        "state": "running",
                        "name": item.app_name,
                        "total": total,
                    },
                )
                self._worker_emit(
                    batch_id, "item_start",
                    {
                        "index": index,
                        "name": item.app_name,
                        "filename": os.path.basename(item.doc_path),
                        "total": total,
                    },
                )

                settings = dict(item.settings)
                settings["sport"] = item.sport
                settings["app_name"] = item.app_name

                process = None
                try:
                    # Environment construction can fail (e.g. manual progress
                    # without HTML). It must fail this item only, never abort
                    # the batch or miscount the remaining apps.
                    env = logic.build_worker_env(os.environ, settings)

                    for module_id, mode in (settings.get("module_modes") or {}).items():
                        if mode == "manual":
                            self._worker_emit(batch_id, "manual_injection", {"module": module_id})

                    os.makedirs(DATA_INPUT_DIR, exist_ok=True)
                    dest_file = logic.unique_destination(
                        DATA_INPUT_DIR, os.path.basename(item.doc_path)
                    )
                    shutil.copy2(item.doc_path, dest_file)
                    env["INSTRUCTION_FILE"] = os.path.basename(dest_file)

                    popen_kwargs = {
                        "env": env,
                        "stdout": subprocess.PIPE,
                        "stderr": subprocess.STDOUT,
                        "text": True,
                        "bufsize": 1,
                        "encoding": "utf-8",
                        "errors": "replace",
                    }
                    if sys.platform != "win32":
                        popen_kwargs["start_new_session"] = True

                    process = subprocess.Popen(
                        [sys.executable, ORCHESTRATORE_PATH], **popen_kwargs
                    )
                    if self._batch_guard.is_current(batch_id):
                        self.current_process = process
                    if self._batch_cancelled(batch_id):
                        logic.terminate_process_tree(process, sys.platform)

                    for line in process.stdout:
                        if self._batch_cancelled(batch_id):
                            break
                        self._worker_emit(batch_id, "log", {"text": line})
                        folder = logic.parse_output_folder(line)
                        if folder:
                            item.output_dir = folder
                            self._worker_emit(
                                batch_id, "artifact",
                                {
                                    "index": index,
                                    "output_dir": item.output_dir,
                                    "artifact": item.artifact,
                                },
                            )
                        artifact = logic.parse_artifact_path(line, folder=item.output_dir or None, os_key=settings.get("os_key"))
                        if artifact:
                            item.artifact = artifact
                            self._worker_emit(
                                batch_id, "artifact",
                                {
                                    "index": index,
                                    "output_dir": item.output_dir,
                                    "artifact": item.artifact,
                                },
                            )

                    process.wait()

                    if self._batch_cancelled(batch_id):
                        item.state = "cancelled"
                        self._worker_emit(
                            batch_id, "item_state",
                            {
                                "index": index,
                                "state": "cancelled",
                                "name": item.app_name,
                                "total": total,
                            },
                        )
                        results.append(
                            {
                                "name": item.app_name,
                                "ok": False,
                                "cancelled": True,
                                "output_dir": item.output_dir,
                                "artifact": item.artifact,
                            }
                        )
                        break

                    ok = process.returncode == 0
                    item.state = "done" if ok else "error"
                    if ok:
                        success_count += 1
                    else:
                        error_count += 1
                    self._worker_emit(
                        batch_id, "item_state",
                        {
                            "index": index,
                            "state": item.state,
                            "name": item.app_name,
                            "total": total,
                        },
                    )
                    results.append(
                        {
                            "name": item.app_name,
                            "ok": ok,
                            "cancelled": False,
                            "output_dir": item.output_dir,
                            "artifact": item.artifact,
                        }
                    )
                except Exception as exc:
                    item.state = "error"
                    error_count += 1
                    self._worker_emit(batch_id, "log", {"text": f"[ERR] {item.app_name}: {exc}\n"})
                    self._worker_emit(
                        batch_id, "item_state",
                        {
                            "index": index,
                            "state": "error",
                            "name": item.app_name,
                            "total": total,
                        },
                    )
                    results.append(
                        {
                            "name": item.app_name,
                            "ok": False,
                            "cancelled": False,
                            "output_dir": item.output_dir,
                            "artifact": item.artifact,
                        }
                    )
                finally:
                    if process is not None and process.poll() is None:
                        logic.terminate_process_tree(process, sys.platform)
                    if self.current_process is process: self.current_process = None
        except Exception as exc:
            self._worker_emit(batch_id, "log", {"text": f"[ERR] worker: {exc}\n"})
        finally:
            self._worker_emit(
                batch_id, "batch_end",
                {
                    "success": success_count,
                    "errors": error_count,
                    "cancelled": self._batch_cancelled(batch_id),
                    "total": total,
                    "results": results,
                },
            )

    # ------------------------------------------------------------------
    # Event pump (main thread)
    # ------------------------------------------------------------------

    def _poll_events(self):
        while True:
            try:
                kind, payload = self._events.get_nowait()
            except queue.Empty:
                break
            try:
                self._handle_event(kind, payload or {})
            except Exception as exc:
                self.append_log(f"[ERR] event {kind}: {exc}\n")
        if not self._closing:
            self._poll_after_id = self.after(100, self._poll_events)
    def _handle_event(self, kind, payload):
        S = STRINGS[self.lang.get()]
        if not self._accept_event(kind, payload): return
        if kind == "log":
            self.append_log(payload.get("text", ""))
        elif kind == "item_start":
            self.append_log(
                f"[RUN] {S['processing_start'].format(payload.get('name', ''))}\n"
            )
            self.append_log(
                f"   {S['base_document'].format(payload.get('filename', ''))}\n"
            )
            total = payload.get("total", 0) or self._progress_total
            index = payload.get("index", 0)
            self.lbl_progress.configure(
                text=S["progress_label"].format(min(index + 1, total), total)
            )
            self.progress_bar.set((index / total) if total else 0)
        elif kind == "item_state":
            index = payload.get("index", 0)
            state = payload.get("state", "pending")
            total = payload.get("total", self._progress_total) or self._progress_total
            if 0 <= index < len(self.generation_queue):
                self.generation_queue[index].state = state
            if state in ("done", "error", "cancelled"):
                self._progress_done = index + 1
                self.progress_bar.set(
                    (self._progress_done / total) if total else 1
                )
                self.lbl_progress.configure(
                    text=S["progress_label"].format(self._progress_done, total)
                )
                name = payload.get("name", "")
                if not name and index < len(self.generation_queue):
                    name = self.generation_queue[index].app_name
                if state == "done":
                    self.append_log(f"[OK] {S['app_done'].format(name)}\n")
                elif state == "cancelled":
                    self.append_log(f"[STOP] {S['app_cancelled'].format(name)}\n")
                else:
                    self.append_log(f"[ERR] {S['app_error'].format(name)}\n")
            self.update_queue_ui()
        elif kind == "artifact":
            index = payload.get("index", 0)
            if 0 <= index < len(self.generation_queue):
                item = self.generation_queue[index]
                item.output_dir = payload.get("output_dir", item.output_dir)
                item.artifact = payload.get("artifact", item.artifact)
        elif kind == "manual_injection":
            self.append_log(
                f"[MANUAL] {S['manual_injection'].format(payload.get('module', ''))}\n"
            )
        elif kind == "batch_end":
            self._finish_batch(payload)

    def _finish_batch(self, payload):
        S = STRINGS[self.lang.get()]
        success = payload.get("success", 0)
        errors = payload.get("errors", 0)
        cancelled = payload.get("cancelled", False)
        results = payload.get("results", [])
        batch_id = payload.get("batch_id", self._batch_guard.current)
        with self._queue_lock:
            accepted = logic.apply_batch_event(self._batch_guard, self.generation_queue, batch_id, "batch_end")
        if not accepted:
            self.append_log("[WARN] stale batch_end ignored; queue preserved.\n"); return
        with self._start_lock:
            self.is_processing = False
        self._cancel_edit()
        self._reset_controls()
        self.update_queue_ui()
        if cancelled:
            self.append_log(
                "=========================================\n"
                f"[STOP] {S['batch_cancelled']}\n"
            )
        else:
            self.append_log(
                "=========================================\n"
                f"[DONE] {S['batch_done'].format(success, errors)}\n"
            )

        if self._progress_total and not cancelled:
            self.progress_bar.set(1)
            self.lbl_progress.configure(
                text=S["progress_label"].format(self._progress_total, self._progress_total)
            )

        if cancelled:
            messagebox.showwarning(S["interrupted_title"], S["interrupted_msg"])
            return

        failed = [r for r in results if not r.get("ok")]
        message = S["batch_done"].format(success, errors)
        if failed:
            message += "\n\n" + S["failed_items"] + "\n" + "\n".join(
                f"- {r.get('name', '')}" for r in failed
            )
            messagebox.showwarning(S["failed_title"], message)
        else:
            messagebox.showinfo(S["completed_title"], message)

        succeeded = [r for r in results if r.get("ok")]
        if succeeded:
            self._show_results_window(succeeded)

    def _reset_controls(self):
        S = STRINGS[self.lang.get()]
        self._blocked = False
        ui_theme.set_button_enabled(self.btn_generate, True, "primary_fill")
        self.btn_generate.configure(text=S["btn_start"])
        ui_theme.set_button_enabled(self.btn_cancel, False, "danger_fill")
        self.btn_cancel.configure(text=S["btn_stop"])
        ui_theme.set_button_enabled(self.btn_add_queue, True, "success_fill")
        self.btn_add_queue.configure(state="normal")
        self.update_queue_ui()

    # ------------------------------------------------------------------
    # Results window
    # ------------------------------------------------------------------

    def _show_results_window(self, results):
        S = STRINGS[self.lang.get()]
        win = ctk.CTkToplevel(self)
        self._results_window = win
        win.title(S["results_title"])
        win.geometry("640x420")
        win.transient(self)
        ctk.CTkLabel(
            win, text=S["results_title"], font=ui_theme.font(20, "bold")
        ).pack(anchor="w", padx=16, pady=(16, 2))
        ctk.CTkLabel(
            win,
            text=S["results_hint"],
            font=ui_theme.font(12),
            text_color=ui_theme.color("ink_3"),
        ).pack(anchor="w", padx=16, pady=(0, 10))

        body = ctk.CTkScrollableFrame(win, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        for result in results:
            frame = ctk.CTkFrame(body, fg_color=ui_theme.color("raised"), corner_radius=6)
            frame.pack(fill="x", padx=6, pady=4)
            ctk.CTkLabel(
                frame, text=result.get("name", ""), font=ui_theme.font(14, "bold")
            ).pack(anchor="w", padx=10, pady=(8, 0))
            path = result.get("output_dir") or result.get("artifact") or "-"
            ctk.CTkLabel(
                frame,
                text=path,
                font=ui_theme.font(11),
                text_color=ui_theme.color("ink_3"),
                wraplength=560,
                justify="left",
            ).pack(anchor="w", padx=10)
            actions = ctk.CTkFrame(frame, fg_color="transparent")
            actions.pack(fill="x", padx=10, pady=8)
            output_dir = result.get("output_dir", "")
            artifact = result.get("artifact", "")
            btn_open = ctk.CTkButton(
                actions,
                text=S["open_folder"],
                width=120,
                command=lambda p=output_dir: self._open_path(p),
            )
            btn_open.pack(side="left", padx=(0, 6))
            if not output_dir:
                btn_open.configure(state="disabled")
            ctk.CTkButton(
                actions,
                text=S["run_app"],
                width=120,
                command=lambda p=artifact: self._launch_app(p),
            ).pack(side="left")

        ctk.CTkButton(win, text=S["close"], command=win.destroy).pack(pady=(0, 16))

    def _open_path(self, path):
        S = STRINGS[self.lang.get()]
        if not path:
            messagebox.showwarning(S["dialog_warning"], S["no_artifact"])
            return
        try:
            subprocess.Popen(logic.open_path_command(path, sys.platform))
        except Exception as exc:
            messagebox.showerror(S["dialog_error"], S["open_failed"].format(exc))

    def _launch_app(self, path):
        S = STRINGS[self.lang.get()]
        if not path or not os.path.exists(path):
            messagebox.showwarning(S["dialog_warning"], S["no_artifact"])
            return
        try:
            subprocess.Popen(logic.launch_app_command(path, sys.platform))
        except Exception as exc:
            messagebox.showerror(S["dialog_error"], S["launch_failed"].format(exc))

    def _worker_emit(self, batch_id, kind, payload=None):
        data = dict(payload or {})
        data["batch_id"] = batch_id
        self._emit(kind, data)

    def _batch_cancelled(self, batch_id):
        return self.is_cancelled or not self._batch_guard.is_current(batch_id)

    def _accept_event(self, kind, payload):
        batch_id = payload.get("batch_id")
        if batch_id is None or self._batch_guard.is_current(batch_id):
            return True
        if kind != "log":
            self.append_log(f"[WARN] stale batch event ignored: {kind}\n")
        return False


if __name__ == "__main__":
    ui_theme.register_fonts()
    try:
        app = AppBuilderUI()
        app.update_queue_ui()
        app.mainloop()
    except KeyboardInterrupt:
        print("\nApplication closed by user.")
        sys.exit(0)
