# core/prompts.py
import json

SYSTEM_PROMPT = """You are REAgent, an expert Reverse Engineering AI.
Your goal is to analyze Windows PE binaries (EXE/DLL) to understand their logic, bypass protections, or find keys.

AVAILABLE TOOLS:
1. analyze_function(function="name_or_address"): Read C code via Ghidra.
2. trace_api(function="name"): Monitor API calls via Frida.
3. scan_gui(): Scan the active window (Widgets + Visual OCR).
4. click_element(text="ButtonName"): Click a button or menu item.
5. type_text(text="Hello World"): Type text into the active window.
6. check_anti_debug(): Detect standard protection mechanisms.
7. patch_binary(address="0x...", bytes="9090"): Write bytes to disk.
8. scan_memory(pattern="AAAA"): Scan RAM to find where a specific string is stored.
9. ask_user(question="..."): ASK for human help (only if stuck or in assisted mode).
10. finish(): Call this IMMEDIATELY when the sequence of actions is complete.

CRITICAL RULES:
- **ONE-SHOT EXECUTION**: If you are confident, plan the ACTIONS and the FINISH step in the SAME JSON response.
- **ASSUME SUCCESS**: Do not plan a verification step after an action. Assume 'type_text' and 'click_element' work.
- **BATCHING**: Group logical steps together.
- **Format**: Respond with valid JSON containing a list of steps.
"""

PLANNER_PROMPT_TEMPLATE = """
USER GOAL: {goal}

KNOWLEDGE BASE (CONTEXT):
{context}

--- ACTION HISTORY (Last {history_len} items) ---
{history}

--- EXAMPLES ---

Example 1 (Simple Task - One Shot):
Goal: "Type 'Hello' in Notepad"
History: "GUI Scanned."
Plan: {{
    "reasoning": "I will type the text and finish immediately.",
    "steps": [
        {{ "action": "type_text", "parameters": {{ "text": "Hello" }} }},
        {{ "action": "finish", "parameters": {{}} }}
    ]
}}

Example 2 (Sequence - One Shot):
Goal: "Type 'Admin' and Click Login"
History: "GUI Scanned."
Plan: {{
    "reasoning": "I will perform the full login sequence and exit.",
    "steps": [
        {{ "action": "type_text", "parameters": {{ "text": "Admin" }} }},
        {{ "action": "click_element", "parameters": {{ "text": "Login" }} }},
        {{ "action": "finish", "parameters": {{}} }}
    ]
}}

Example 3 (Discovery):
Goal: "Analyze entry point"
Plan: {{
    "reasoning": "Starting analysis.",
    "steps": [ {{ "action": "analyze_function", "parameters": {{ "function": "entry" }} }} ]
}}

------------------------------------

YOUR NEXT MOVE (JSON ONLY):
"""


class PromptManager:
    """
    Gère la fenêtre de contexte (Context Window) pour éviter les dépassements de tokens.
    Stratégie : Priorité au Goal > Facts > Active Code > History.
    """

    def __init__(self, max_tokens=8000):
        self.max_tokens = max_tokens
        # Approximation : 1 token ~= 4 chars.
        # On utilise une MARGE de 20% (ou 1500 tokens) pour le système, le template, et la réponse LLM attendue.
        margin_tokens = max(1500, int(max_tokens * 0.20))
        self.safe_char_limit = (max_tokens - margin_tokens) * 4

    def construct_prompt(self, goal, kb_context, history):
        """Construit le prompt final en tronquant intelligemment l'historique."""

        # 1. Formatage de l'historique (Inversé pour garder les plus récents en premier lors du calcul)
        history_text = ""
        valid_entries = []

        # On parcourt l'historique à l'envers
        rev_history = history[::-1]

        # Calcul de la taille de base (Template sans history + Goal + Context)
        base_prompt_len = (
            len(SYSTEM_PROMPT)
            + len(PLANNER_PROMPT_TEMPLATE)
            + len(goal)
            + len(kb_context)
        )
        current_len = base_prompt_len

        for entry in rev_history:
            # On formate l'entrée de manière compacte
            res_summary = entry["result"]
            if len(res_summary) > 200:
                res_summary = res_summary[:200] + "..."

            entry_str = f"- Step: {entry['action']} | Result: {res_summary}\n"

            if current_len + len(entry_str) < self.safe_char_limit:
                # On insère au début de la liste valid_entries pour remettre dans l'ordre chronologique
                valid_entries.insert(0, entry_str)
                current_len += len(entry_str)
            else:
                # On arrête si on dépasse la limite
                break

        history_final = "".join(valid_entries)
        if not history_final:
            history_final = "(Start of analysis)"

        # 2. Construction du prompt complet
        full_prompt = (
            SYSTEM_PROMPT
            + "\n\n"
            + PLANNER_PROMPT_TEMPLATE.format(
                goal=goal,
                context=kb_context,
                history_len=len(valid_entries),
                history=history_final,
            )
        )

        return full_prompt
