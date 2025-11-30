# tools/gui/interactor.py
import psutil
import time
import subprocess
import os
from pywinauto import Application
from rich.console import Console

# Import du module Vision local
from tools.gui.vision import VisionSystem

console = Console()


class GuiInteractor:
    def __init__(self):
        self.vision = VisionSystem()

    def _get_target_pid(self, target_path):
        """Trouve le PID si le programme tourne déjà."""
        target_name = os.path.basename(target_path).lower()
        for proc in psutil.process_iter(["pid", "name"]):
            try:
                if proc.info["name"].lower() == target_name:
                    return proc.info["pid"]
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                pass
        return None

    def _get_or_launch_app(self, target_path):
        """Récupère l'application via Pywinauto. Si éteinte, la lance."""
        # 1. Vérification Processus
        pid = self._get_target_pid(target_path)

        if not pid:
            console.print(
                f"[yellow]Processus non trouvé. Lancement de {target_path}...[/yellow]"
            )
            try:
                # Utilisation de subprocess.Popen pour un lancement non bloquant
                proc = subprocess.Popen(target_path, shell=False)
                pid = proc.pid
                time.sleep(2)  # Attente chargement GUI
            except Exception as e:
                console.print(f"[red]Impossible de lancer le programme : {e}[/red]")
                return None

        # 2. Connexion UIA
        try:
            # Backend UIA est crucial pour les apps modernes
            app = Application(backend="uia").connect(process=pid)
            win = app.top_window()

            if win.is_minimized():
                win.restore()
            win.set_focus()

            return win
        except Exception as e:
            console.print(f"[red]Erreur connexion GUI (PID={pid}): {e}[/red]")
            return None

    def scan_open_windows(self, target_path):
        """Scan Hybride : Code (UIA) + Vision (OCR)"""
        win = self._get_or_launch_app(target_path)
        if not win:
            return "GUI: ECHEC. Impossible d'accéder à l'interface."

        try:
            title = win.window_text()
            report = [f"=== GUI REPORT (Window: '{title}') ==="]

            # --- PARTIE 1 : Code (Rapide & Fiable) ---
            report.append("-- INTERACTIVE ELEMENTS (UIA Code) --")
            elements = []
            for child in win.descendants():
                try:
                    txt = child.window_text()
                    rect = child.rectangle()
                    # Filtre : Visible + Types pertinents
                    if (
                        txt
                        and rect.width() > 0
                        and child.element_info.control_type
                        in [
                            "Button",
                            "MenuItem",
                            "Edit",
                            "Text",
                        ]  # Ajout de Text pour le contexte
                    ):
                        elements.append(
                            f" - [{child.element_info.control_type}] '{txt}'"
                        )
                except:
                    pass

            if elements:
                report.extend(list(set(elements))[:25])  # Limite 25
            else:
                report.append("(Aucun élément code détecté)")

            # --- PARTIE 2 : Vision (Lent & Complet) ---
            report.append("\n-- VISUAL TEXT (OCR Scan) --")
            try:
                img = win.capture_as_image()
                screenshot_path = os.path.join(
                    "outputs", f"scan_{int(time.time())}.png"
                )

                ocr_lines = self.vision.scan_full_window(img, save_path=screenshot_path)

                if ocr_lines:
                    report.extend([f" ' {l} '" for l in ocr_lines[:25]])
                    report.append(
                        f"\n[Screenshot saved: {os.path.basename(screenshot_path)}]"
                    )
                else:
                    report.append("(OCR n'a rien lu)")
            except Exception as e:
                report.append(f"(Erreur Vision: {e})")

            return "\n".join(report)

        except Exception as e:
            return f"GUI Scan Error: {e}"

    def click_button(self, target_path, button_text):
        """Clic Hybride : Essaie UIA, sinon Fallback Vision."""
        win = self._get_or_launch_app(target_path)
        if not win:
            return False

        console.print(f"[dim]GUI: Recherche standard de '{button_text}'...[/dim]")

        # --- STRATÉGIE 1 : UIA ---
        found_elem = None
        try:
            for child in win.descendants():
                try:
                    # Match insensible à la casse
                    if button_text.lower() in child.window_text().lower():
                        found_elem = child
                        break
                except:
                    pass

            if found_elem:
                found_elem.click_input()
                console.print(
                    f"[green]GUI: Clic UIA sur '{found_elem.window_text()}'[/green]"
                )
                return True
        except Exception as e:
            console.print(f"[dim]UIA click failed: {e}[/dim]")

        # --- STRATÉGIE 2 : VISION ---
        console.print(
            f"[yellow]GUI: Élément introuvable par code. Tentative VISION (OCR)...[/yellow]"
        )
        try:
            img = win.capture_as_image()
            coords = self.vision.find_text_on_image(img, button_text)

            if coords:
                local_x, local_y = coords
                # Clic via méthode 'click_input' sur la fenêtre principale aux coords relatives
                win.click_input(coords=(local_x, local_y))
                console.print(
                    f"[green]GUI: Clic VISION effectué à ({local_x}, {local_y})[/green]"
                )
                return True
            else:
                console.print(
                    f"[red]GUI: Échec Vision. Texte '{button_text}' introuvable visuellement.[/red]"
                )
                return False

        except Exception as e:
            console.print(f"[red]Erreur Vision Fallback: {e}[/red]")
            return False

    def send_text(self, target_path, text):
        """Envoie du texte à la fenêtre principale (Simule une frappe clavier)."""
        win = self._get_or_launch_app(target_path)
        if not win:
            return False
        try:
            # type_keys est le plus fiable pour simuler la frappe.
            win.type_keys(text, with_spaces=True, with_newlines=True)
            console.print(f"[green]GUI: Texte '{text}' envoyé.[/green]")
            return True
        except Exception as e:
            console.print(f"[red]Type Error: {e}[/red]")
            return False
