# main.py
import argparse
import os
import sys
from rich.console import Console
from rich.panel import Panel
from rich.prompt import Confirm

# --- IMPORTS ---
from core.orchestrator import AgentOrchestrator

console = Console()


def print_banner():
    console.print(
        Panel.fit(
            "[bold green]REAgent v0.4 (Phase 1)[/bold green]\nAutonomous AI-Powered Reverse Engineering Agent",
            subtitle="DeepSeek-Coder | Frida | Ghidra | Pywinauto | OCR Vision",
            border_style="green",
        )
    )


def generate_report(target, history_log, output_dir="."):
    """Génère le rapport à partir de l'historique d'exécution RÉEL."""
    filename = f"report_{os.path.basename(target)}.md"
    report_path = os.path.join(output_dir, filename)

    report = f"# Rapport d'Analyse REAgent\n\n"
    report += f"**Cible:** `{target}`\n"
    report += f"**Date:** {os.path.basename(target)}\n\n"

    report += "## 1. Exécution et Résultats\n"

    # On parcourt l'historique réel
    if isinstance(history_log, list) and history_log:
        for entry in history_log:
            act = entry.get("action", "Unknown")
            res = entry.get("result", "N/A")
            # Timestamp optionnel
            ts = entry.get("timestamp", 0)

            icon = (
                "✅" if "SUCCESS" in str(res) else "❌" if "FAILED" in str(res) else "ℹ️"
            )

            report += f"### {icon} {act}\n"
            report += f"**Résultat:** `{res}`\n\n"

            # Ajout des paramètres si disponibles pour le debug
            if "params" in entry and entry["params"]:
                report += f"> Params: `{entry['params']}`\n\n"
    else:
        report += "Pas d'historique disponible ou session vide.\n"

    try:
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report)
        console.print(f"\n[bold green]Rapport généré : {report_path}[/bold green]")
        # Ouvrir le dossier (Windows)
        try:
            os.startfile(output_dir)
        except:
            pass
    except Exception as e:
        console.print(f"[red]Erreur écriture rapport: {e}[/red]")


def main():
    try:
        print_banner()
    except:
        pass

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--files",
        nargs="+",
        required=True,
        help="Path to the target executable and optional DLLs",
    )
    parser.add_argument(
        "--target",
        required=True,
        help="The goal of the analysis (e.g. 'Find the license key')",
    )
    parser.add_argument(
        "--mode",
        choices=["autonomous", "assisted"],
        default="autonomous",
        help="'autonomous' runs fully automatically. 'assisted' asks for confirmation before actions.",
    )
    args = parser.parse_args()

    target_file = os.path.abspath(args.files[0])
    if not os.path.exists(target_file):
        console.print(f"[red]Erreur : Fichier introuvable {target_file}[/red]")
        sys.exit(1)

    console.print(f"[bold cyan]Cible :[/bold cyan] {target_file}")
    console.print(f"[bold cyan]Objectif :[/bold cyan] {args.target}")
    console.print(f"[bold cyan]Mode :[/bold cyan] {args.mode}")

    # Setup Workspace
    OUTPUT_DIR = os.path.abspath("outputs")
    if not os.path.exists(OUTPUT_DIR):
        os.makedirs(OUTPUT_DIR, exist_ok=True)

    # 1. ORCHESTRATION
    # On passe le mode à l'orchestrateur
    orchestrator = AgentOrchestrator(mode=args.mode)

    # history contient la liste des actions RÉELLEMENT effectuées et leurs résultats
    execution_history = orchestrator.run(args.target, target_file)

    if not execution_history:
        console.print("[red]L'agent n'a rien produit (Liste vide).[/red]")
        # On génère quand même un rapport vide pour le log

    # 2. RAPPORT
    generate_report(target_file, execution_history, output_dir=OUTPUT_DIR)


if __name__ == "__main__":
    main()
