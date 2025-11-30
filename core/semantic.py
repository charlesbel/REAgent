# core/semantic.py
import os
from core.llm_engine import RELLM
from core.knowledge_base import KnowledgeBase


class SemanticAnalyzer:
    def __init__(self):
        self.llm = RELLM()
        # Initialisation de la KnowledgeBase pour récupérer les renommages existants
        self.kb = KnowledgeBase(workspace_dir=os.path.abspath("outputs"))

    def analyze_code(self, raw_code):
        """
        Analyse un bout de code C décompilé et propose un résumé et un nom de fonction candidat.
        """
        if not raw_code or len(raw_code) < 10:
            return None

        # 1. Préparation du contexte sémantique (RAG-lite)
        # On injecte les renommages connus pour aider le LLM à être cohérent.
        semantic_hints = []
        # On prend les 10 dernières fonctions analysées pour la cohérence
        summaries = self.kb.data.get("function_summaries", {})
        for addr, data in list(summaries.items())[-10:]:
            semantic_hints.append(
                f"// Known: {addr} is {data['name']}: {data['summary'][:50]}"
            )

        semantic_hints_str = "\n".join(semantic_hints)

        # 2. Construction du Prompt (Limitée à 4000 chars pour le code)
        # On utilise une limite de 4000 chars pour le code, car le prompt entier doit rester petit.
        # Le reste du contexte est pris par les 'semantic_hints'.
        code_to_analyze = raw_code[:4000]

        prompt = f"""
You are a Senior Malware Analyst. Your task is to analyze decompiled C pseudo-code and provide a summary and a concise name.
Use the existing semantic knowledge to ensure consistent naming.

KNOWN SEMANTICS (HINTS):
{semantic_hints_str}

CODE TO ANALYZE:
{code_to_analyze}

TASK:
1. Explain briefly what the function does (Summary).
2. Suggest a concise, readable naming convention (snake_case).
3. If it is a generic utility, use a clear name (e.g., 'hex_to_string').

RETURN JSON ONLY:
{{
"summary": "Brief description...",
"suggested_name": "function_name"
}}
"""
        return self.llm.generate_json(prompt)

    # NOTE: Cette fonction est désormais obsolète, car l'agent utilise directement
    # le renommage pour les futures analyses, sans modifier le code source brut ici.
    def rename_functions_in_code(self, c_code, semantic_data):
        """
        (Fonction de rapport uniquement)
        Applique le renommage sur le code textuel pour le rapport si nécessaire.
        """
        if not semantic_data or "suggested_name" not in semantic_data:
            return c_code

        # Logique de remplacement simple (ne modifie pas Ghidra)
        # TODO: Implémenter le replace intelligent regex si besoin.
        return c_code
