# core/orchestrator.py
import yaml
import json
import os
import time
import re
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Prompt
from rich import print

from core.llm_engine import RELLM
from core.prompts import PromptManager
from core.knowledge_base import KnowledgeBase
from core.semantic import SemanticAnalyzer

# Tools
from tools.static.pe_parser import PEParser
from tools.static.ghidra_bridge import GhidraBridge
from tools.static.ordinal_mapper import OrdinalMapper
from tools.static.patcher import BinaryPatcher
from tools.static.crypto_detector import CryptoDetector
from tools.gui.interactor import GuiInteractor
from tools.dynamic.debugger_ctl import DynamicEngine

console = Console()


class AgentOrchestrator:
    def __init__(self, mode="autonomous"):
        self.llm = RELLM()
        self.mode = mode  # 'autonomous' ou 'assisted'
        self.max_iterations = 20
        self.prompt_manager = PromptManager()

        # Initialisation des outils qui seront réutilisés dans la boucle
        self.ghidra = GhidraBridge()
        self.gui = GuiInteractor()
        self.dyn = DynamicEngine()
        self.semantic = SemanticAnalyzer()
        self.crypto = CryptoDetector()
        self.mapper = OrdinalMapper()  # NOUVEAU

    def _initialize_knowledge(self, kb, file_path):
        """Phase 0: Découverte de l'environnement (PE, Crypto, Ordinals)."""
        console.print("[bold blue]🌍 Scan Initial de l'environnement...[/bold blue]")

        # Déclaration de l'outil Patcher ici pour qu'il ait le bon chemin initial
        self.patcher = BinaryPatcher(file_path)

        # 1. Scan PE de la cible
        try:
            parser = PEParser(file_path)
            info = parser.get_basic_info()
            kb.data["binary_info"] = info
            kb.add_fact(
                "STATIC",
                f"Binary: {info['arch']} {info['type']}, Entry: {info['entry_point_rva']}",
            )

            # Stockage des imports pour la résolution
            imports = parser.get_imports()
            kb.data["modules"] = {
                k: None for k in imports.keys()
            }  # Enregistrement des dépendances

        except Exception as e:
            console.print(f"[red]Init PE Error: {e}[/red]")
            return  # Ne pas continuer si le parsing PE de base échoue

        # 2. Crypto Scan
        try:
            algos = self.crypto.scan(file_path)
            if algos:
                kb.add_fact("CRYPTO", f"Detected Algorithms: {', '.join(algos)}")
            else:
                kb.add_fact("CRYPTO", "No standard crypto constants found.")
        except Exception as e:
            console.print(f"[red]Init Crypto Error: {e}[/red]")

        # 3. Ordinal Mapping (Gestion Multi-Fichiers)
        try:
            resolved_map = self.mapper.resolve_ordinals(file_path)
            if resolved_map:
                kb.data["ordinal_map"] = resolved_map
                count = sum(len(v) for v in resolved_map.values())
                kb.add_fact(
                    "STATIC", f"Resolved {count} ordinal imports across modules."
                )
        except Exception as e:
            console.print(f"[red]Init Ordinal Mapping Error: {e}[/red]")

        kb.save()

    def _is_action_done(self, history, action, params):
        """Vérifie si une action non-répétable a déjà réussi."""
        # Les actions 'scan_gui', 'finish', 'ask_user' sont toujours autorisées (ou ont un effet de sortie)
        if action in ["scan_gui", "finish", "ask_user"]:
            return False

        for entry in history:
            if entry["action"] == action and "SUCCESS" in entry["result"]:
                prev_params = entry.get("params", {})
                # On compare les paramètres JSON (dict) pour éviter de refaire la même chose
                if params == prev_params:
                    return True
        return False

    def run(self, target_goal, file_path):
        workspace = os.path.abspath("outputs")
        kb = KnowledgeBase(workspace, reset=True)
        kb.data["target"] = target_goal

        # --- PHASE 0 : INITIALISATION ---
        self._initialize_knowledge(kb, file_path)

        # Boucle OODA
        iteration = 0
        while iteration < self.max_iterations:
            iteration += 1
            console.print(
                f"\n[bold magenta]🔄 Loop {iteration}/{self.max_iterations} ({self.mode})[/bold magenta]"
            )

            # 1. Construction du Context intelligent (O)
            kb_context = kb.get_context_for_llm()
            prompt = self.prompt_manager.construct_prompt(
                goal=target_goal, kb_context=kb_context, history=kb.data["history"]
            )

            # 2. Planification (O/D)
            console.print("[yellow]🧠 Thinking...[/yellow]")
            plan_json = self.llm.generate_json(prompt)

            if not plan_json or "steps" not in plan_json:
                console.print("[red]Plan vide. Forcing GUI Scan.[/red]")
                plan_json = {"steps": [{"action": "scan_gui", "parameters": {}}]}

            steps = plan_json["steps"]

            # --- INTERVENTION HUMAINE (Assisted Mode) ---
            if self.mode == "assisted":
                console.print(Panel(json.dumps(steps, indent=2), title="Plan Proposé"))
                confirm = Prompt.ask(
                    "Exécuter ce plan ?", choices=["y", "n", "edit"], default="y"
                )
                if confirm == "n":
                    console.print("[red]Plan annulé par l'utilisateur.[/red]")
                    kb.add_action_result(
                        "user_interrupt",
                        "Plan cancelled by user.",
                        params={"reason": "User veto"},
                    )
                    continue
                elif confirm == "edit":
                    new_instr = Prompt.ask(
                        "Nouvelle instruction pour l'agent (sera ajoutée aux faits)"
                    )
                    kb.add_fact("USER_INSTRUCT", new_instr)
                    continue

            # 3. Exécution (A)
            batch_success = True
            for i, step in enumerate(steps):
                action = step.get("action")
                params = step.get("parameters", {})
                reason = step.get("reasoning", "N/A")

                if self._is_action_done(kb.data["history"], action, params):
                    console.print(f"[dim]Saut de '{action}' (Déjà fait).[/dim]")
                    continue

                console.print(
                    Panel(
                        f"Step {i+1}/{len(steps)}: [bold cyan]{action}[/bold cyan] {str(params)}\nRaison: [dim]{reason}[/dim]",
                        title="Exécution",
                    )
                )

                result_log = "DONE"
                success = True

                # --- TOOL DISPATCH ---
                if action == "finish":
                    console.print("[bold green]🏆 OBJECTIF ATTEINT ![/bold green]")
                    return kb.data["history"]

                elif action == "ask_user":
                    q = params.get("question", "What should I do?")
                    print(f"[bold yellow]❓ AGENT ASK:[/bold yellow] {q}")
                    user_resp = Prompt.ask("Votre réponse")
                    result_log = f"User Answer: {user_resp}"
                    kb.add_fact("USER_HINT", f"Q: {q} | A: {user_resp}")
                    # Le LLM aura le hint dans la prochaine itération

                elif action == "analyze_function":
                    func_name = params.get("function", "entry")
                    # L'Entry Point est le seul cas où on demande une deep_analysis pour le contexte.
                    deep = func_name == "entry" or func_name.startswith(
                        "0x"
                    )  # Peut être ajusté

                    res = self.ghidra.decompile_function(
                        file_path, func_name, deep_analysis=deep
                    )

                    if res and "code" in res:
                        # Semantic Analysis (LLM)
                        # On ajoute les APIs/Strings extraites par ghidra_worker au code pour le LLM
                        context_ext = f"\n// STRINGS: {res.get('strings_ref', [])}\n// APIs: {res.get('apis_ref', [])}"
                        code_for_llm = res["code"] + context_ext

                        analysis = self.semantic.analyze_code(code_for_llm)

                        sem_name = (
                            analysis.get("suggested_name", "unknown")
                            if analysis
                            else func_name
                        )
                        sem_summ = (
                            analysis.get("summary", "No summary")
                            if analysis
                            else "No summary"
                        )

                        # Storage intelligent
                        addr = res.get(
                            "address", func_name
                        )  # Utilise l'adresse Ghidra si dispo
                        kb.add_function_summary(addr, sem_name, sem_summ)
                        kb.add_fact("CODE", f"Analyzed {func_name} -> {sem_name}")

                        result_log = f"SUCCESS: Renamed to {sem_name}. Summary: {sem_summ[:50]}..."
                    else:
                        result_log = (
                            "FAILED: Decompilation error or function not found."
                        )
                        success = False

                elif action == "scan_gui":
                    report = self.gui.scan_open_windows(file_path)
                    kb.add_fact("GUI", "Window scanned.")
                    result_log = f"SUCCESS: GUI Report: {report[:200]}..."

                elif action == "click_element":
                    if self.gui.click_button(file_path, params.get("text")):
                        result_log = f"SUCCESS: Clicked {params.get('text')}"
                    else:
                        result_log = "FAILED: Click failed (Vision fallback used?)."
                        success = False

                elif action == "type_text":
                    if self.gui.send_text(file_path, params.get("text")):
                        result_log = f"SUCCESS: Typed '{params.get('text')}'"
                    else:
                        result_log = "FAILED: Type text failed."
                        success = False

                elif action == "patch_binary":
                    # L'orchestrateur utilise l'objet patcher initialisé avec le fichier cible.
                    try:
                        addr = params.get("address")
                        b_val = (
                            bytes.fromhex(params.get("bytes"))
                            if isinstance(params.get("bytes"), str)
                            else params.get("bytes")
                        )

                        path = self.patcher.apply_patch(
                            addr, b_val, output_dir=workspace
                        )

                        if path:
                            # NOTE: On NE change PAS le file_path ici. L'agent doit re-analyser le nouveau fichier
                            result_log = f"SUCCESS: Patched file saved to {os.path.basename(path)}"
                            kb.add_fact(
                                "BINARY",
                                f"Patched binary created: {os.path.basename(path)}. Rerun analysis on it.",
                            )
                        else:
                            result_log = "FAILED: Patch operation failed."
                            success = False
                    except Exception as e:
                        result_log = f"FAILED: Patch error: {e}"
                        success = False

                elif action == "scan_memory":
                    logs = self.dyn.run_with_hooks(
                        file_path, "scan_memory", scan_pattern=params.get("pattern")
                    )
                    found = any("FOUND" in l for l in logs) if logs else False
                    result_log = f"SUCCESS: Scan finished. Found: {found}"
                    if found:
                        kb.add_fact(
                            "MEMORY", f"Pattern {params.get('pattern')} found in RAM."
                        )

                elif action == "trace_api":
                    func = params.get("function", "CreateFileW")
                    logs = self.dyn.run_with_hooks(
                        file_path, "trace_api", target_func=func
                    )
                    result_log = f"SUCCESS: Traced {func}. Logs: {len(logs)} entries."

                elif action == "check_anti_debug":
                    # Le LLM sait déjà ce qu'il a trouvé statiquement via la KB.
                    # Ici on force un check dynamique via Frida.
                    logs = self.dyn.run_with_hooks(file_path, "bypass_antidebug")
                    result_log = f"SUCCESS: Dynamic Check finished. Last Log: {logs[-1] if logs else 'N/A'}"

                else:
                    result_log = f"FAILED: Unknown action: {action}"
                    success = False

                # 4. Observation et Sauvegarde (O)
                kb.add_action_result(action, result_log, params)

                if not success:
                    console.print("[red]⚠️ Interruption séquence (échec).[/red]")
                    batch_success = False
                    break

                time.sleep(0.5)

        return kb.data["history"]
