"""Configurazione deterministica per i test di generazione."""

APP_NAME = "AppDiProva"
SPORT_NAME = "MMA"

SYSTEM_PROMPT = "Sei {APP_NAME}, coach di MMA. Rispondi in italiano."
PERSONALIZED_CONTEXT = "Contesto di prova: nessun dato reale."
VARIABLES_TO_EXTRACT = "[]"

# PROFILE_QUESTIONS deve esistere: config_inject lo usa come default eagerly.
PROFILE_QUESTIONS = [
    {
        "key": "q_prova_uno",
        "section": "Prova",
        "title": "Domanda uno",
        "question": "Testo della domanda uno del fixture",
        "type": "text",
    },
    {
        "key": "q_prova_due",
        "section": "Prova",
        "title": "Domanda due",
        "question": "Testo della domanda due del fixture",
        "type": "number",
    },
]

CLIENTS_PROFILE_QUESTIONS = [
    {
        "key": "1_primary_goal",
        "section": "Obiettivi",
        "title": "Obiettivo primario",
        "question": "Qual e' il numero da raggiungere?",
        "type": "number",
    },
    {
        "key": "2_specific_goal",
        "section": "Obiettivi",
        "title": "Obiettivo specifico",
        "question": "Descrivi il risultato atteso.",
        "type": "text",
    },
]

PROMPT_BUTTONS_LOGIC = (
    "bindPrompt('prompt-btn-prova-a', \"COMANDO_RAPIDO_A del fixture\");\n"
    "bindPrompt('prompt-btn-prova-b', \"COMANDO_RAPIDO_B del fixture\");"
)

CUSTOM_PROGRESS_HTML = (
    '<div class="field"><label for="prova-field">Campo prova</label>'
    '<input type="number" id="prova-field"></div>'
)
