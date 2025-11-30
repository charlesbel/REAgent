import subprocess
import os
import json
import yaml
import shutil
import time
from rich.console import Console

console = Console()


class GhidraBridge:
    def __init__(self):
        self.config = self._load_config()
        self.headless_path = self.config["tools"].get("ghidra_headless_path")
        self.project_dir = os.path.abspath(
            self.config["tools"].get("ghidra_project_dir", "./temp_ghidra_proj")
        )
        self.project_name = "REAgent_Storage"

        if not os.path.exists(self.project_dir):
            os.makedirs(self.project_dir, exist_ok=True)

    def _load_config(self):
        try:
            with open("config.yaml", "r") as f:
                return yaml.safe_load(f)
        except:
            # Fallback si config.yaml n'existe pas ou est illisible
            return {"tools": {}}

    def _clean_locks(self):
        """Supprime les verrous Ghidra qui bloquent le processus"""
        lock_file = os.path.join(self.project_dir, self.project_name + ".gpr.lock")
        if os.path.exists(lock_file):
            try:
                os.remove(lock_file)
                console.print("[yellow]Verrou Ghidra (.lock) supprimé.[/yellow]")
            except:
                pass

        rep_dir = os.path.join(self.project_dir, self.project_name + ".rep")
        if os.path.exists(rep_dir):
            for f in os.listdir(rep_dir):
                if f.endswith(".lock") or f == "db.2.lock":
                    try:
                        os.remove(os.path.join(rep_dir, f))
                        console.print(f"[yellow]Verrou interne {f} supprimé.[/yellow]")
                    except:
                        pass

    def decompile_function(
        self, binary_path, function_target="entry", deep_analysis=False
    ):
        """
        Lance Ghidra headless pour décompiler la fonction cible.
        deep_analysis est utilisé pour l'Entry Point (Main) afin de récupérer les enfants.
        """
        if not self.headless_path or not os.path.exists(self.headless_path):
            console.print(f"[red]Ghidra introuvable à : {self.headless_path}[/red]")
            return None

        # 1. Nettoyage préventif
        self._clean_locks()

        filename = os.path.basename(binary_path)
        # Utilisation d'un chemin ABSOLU pour le JSON de sortie
        output_json = os.path.abspath(f"ghidra_result_{filename}.json")

        if os.path.exists(output_json):
            os.remove(output_json)

        script_path = os.path.abspath("tools/static")
        script_name = "ghidra_worker.py"

        # Copie locale (CRITIQUE : On doit s'assurer que la copie fonctionne)
        temp_bin_path = os.path.join(self.project_dir, filename)

        # On ne copie que si le fichier n'est pas déjà là ou s'il est différent
        if not os.path.exists(temp_bin_path):
            try:
                console.print(
                    f"[dim]Copie de {binary_path} vers {temp_bin_path}...[/dim]"
                )
                # On utilise copyfile au lieu de copy2 pour éviter les erreurs de droits sur les métadonnées (System32)
                shutil.copyfile(binary_path, temp_bin_path)
            except Exception as e:
                console.print(
                    f"[red]ERREUR FATALE: Impossible de copier le binaire cible.[/red]"
                )
                console.print(f"[red]Raison : {e}[/red]")
                return None

        # Commande de base
        # On passe un flag 'deep' au script pour savoir s'il doit analyser les fonctions appelées.
        cmd = [
            self.headless_path,
            self.project_dir,
            self.project_name,
            "-scriptPath",
            script_path,
            "-postScript",
            script_name,
            function_target,  # Args 1: Target function name/address
            output_json,  # Args 2: Output JSON path
            "deep" if deep_analysis else "shallow",  # Args 3: Deep analysis flag
        ]

        # 2. Stratégie : Fast Path ou Import ?
        project_gpr = os.path.join(self.project_dir, self.project_name + ".gpr")
        is_fast_mode = os.path.exists(project_gpr)

        if is_fast_mode:
            console.print(
                f"[bold green]Ghidra: Mode Rapide (Projet existant)...[/bold green]"
            )
            # -process: force Ghidra à traiter le binaire sans le réimporter s'il est déjà dans le projet.
            final_cmd = cmd + ["-process", filename, "-noanalysis"]
        else:
            console.print(
                f"[bold blue]Ghidra: Premier Import (Patience ~2 min)...[/bold blue]"
            )
            # -import: Nécessaire pour initialiser le projet la première fois.
            final_cmd = cmd + ["-import", temp_bin_path]

        try:
            # Timeout augmenté à 600s (10 min) pour les gros fichiers
            console.print("[dim]Lancement de Ghidra Headless...[/dim]")
            result = subprocess.run(
                final_cmd, capture_output=True, text=True, timeout=600
            )

            if os.path.exists(output_json):
                try:
                    with open(output_json, "r") as f:
                        data = json.load(f)
                    # Nettoyage
                    os.remove(output_json)
                    return data
                except json.JSONDecodeError:
                    console.print(
                        "[red]Le fichier JSON produit par Ghidra est corrompu.[/red]"
                    )
                    return None

            # --- GESTION D'ERREUR AMÉLIORÉE ---
            console.print("[red]Ghidra n'a rien produit. Affichage des logs :[/red]")

            logs = result.stdout + "\n" + result.stderr
            lines = logs.splitlines()

            if len(lines) > 20:
                console.print("\n".join(lines[-20:]))  # Affiche les 20 dernières lignes
            else:
                console.print(logs)

            return None

        except subprocess.TimeoutExpired:
            console.print(
                "[red]Timeout Ghidra ! Le processus a pris trop de temps.[/red]"
            )
            return None
        except Exception as e:
            console.print(f"[red]Erreur Bridge Inattendue: {e}[/red]")
            return None
