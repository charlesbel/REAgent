# core/knowledge_base.py
import json
import os
from datetime import datetime
from rich.console import Console

console = Console()


class KnowledgeBase:
    def __init__(self, workspace_dir, reset=False):
        self.file_path = os.path.join(workspace_dir, "knowledge.json")
        self.data = {
            "target": "",
            "binary_info": {},
            "modules": {},  # Map des DLLs/EXE analysés (Nom -> Chemin)
            "ordinal_map": {},  # NOUVEAU: Résolution des ordinals (DLL -> {ID: Name})
            "function_summaries": {},  # { "0xAddr": {name: str, summary: str} }
            "facts": [],
            "history": [],
        }

        if reset and os.path.exists(self.file_path):
            try:
                os.remove(self.file_path)
                console.print("[dim]Mémoire précédente effacée (Reset).[/dim]")
            except:
                pass

        self._load()

    def _load(self):
        if os.path.exists(self.file_path):
            try:
                with open(self.file_path, "r") as f:
                    self.data = json.load(f)
            except:
                pass

    def save(self):
        try:
            with open(self.file_path, "w") as f:
                json.dump(self.data, f, indent=2)
        except Exception as e:
            console.print(f"[red]Erreur sauvegarde KB: {e}[/red]")

    def add_fact(self, category, description):
        clean_desc = (
            description[:200] + "..." if len(description) > 200 else description
        )
        fact = f"[{category.upper()}] {clean_desc}"
        # Eviter les doublons exacts
        if fact not in self.data["facts"]:
            self.data["facts"].append(fact)
            self.save()

    def add_function_summary(self, address, name, summary):
        """Stocke la connaissance sémantique compressée pour le RAG."""
        self.data["function_summaries"][address] = {"name": name, "summary": summary}
        self.save()

    def add_action_result(self, action, result_summary, params=None):
        clean_result = str(result_summary)
        # Troncature stricte pour le stockage disque (on garde 1000 chars max)
        if len(clean_result) > 1000:
            clean_result = clean_result[:1000] + "... [TRUNCATED ON DISK]"

        entry = {
            "timestamp": datetime.now().isoformat(),
            "action": action,
            "params": params,
            "result": clean_result,
        }
        self.data["history"].append(entry)
        self.save()

    def get_context_for_llm(self):
        """Génère le bloc de contexte optimisé."""
        context = "--- KNOWLEDGE BASE ---\n"

        # 1. Target Info
        if self.data["binary_info"]:
            info = self.data["binary_info"]
            context += f"Target: {info.get('arch')} {info.get('type')}, Entry: {info.get('entry_point_rva')}\n"

        # 2. Known Modules (Dependency Graph)
        if self.data["modules"]:
            context += "Modules/DLLs found:\n"
            for name in self.data["modules"].keys():
                context += f"- {name}\n"

        # 3. Ordinal Map (API Resolution)
        if self.data["ordinal_map"]:
            context += "API Resolution (Ordinals):\n"
            for dll, mapping in self.data["ordinal_map"].items():
                context += f"- {dll} has {len(mapping)} resolved ordinals.\n"

        # 4. Facts (Last 10 most relevant)
        facts = self.data["facts"]
        if facts:
            context += "\nKey Facts:\n"
            # On prend les 10 plus récents
            for f in facts[-10:]:
                context += f"- {f}\n"

        # 5. Semantic Map (Understanding of code)
        summaries = self.data["function_summaries"]
        if summaries:
            context += "\nAnalyzed Functions (Semantic Map):\n"
            for addr, data in list(summaries.items())[-10:]:
                context += f"- {addr} ({data['name']}): {data['summary'][:50]}...\n"

        return context
