# tools/dynamic/debugger_ctl.py
import frida
import time
from rich.console import Console
from tools.dynamic.bypass_strategies import FridaScripts
from tools.dynamic.memory_scanner import MemoryScanner

console = Console()


class DynamicEngine:
    def __init__(self):
        self.device = frida.get_local_device()
        self.logs = []

    def _on_message(self, message, data):
        """Callback pour traiter les messages reçus du script JS (Frida)."""
        if message["type"] == "send":
            payload = message["payload"]
            if isinstance(payload, dict) and "msg" in payload:
                msg_type = payload.get("type", "INFO").upper()
                if msg_type == "SUCCESS":
                    color = "green"
                elif msg_type == "WARN":
                    color = "yellow"
                elif msg_type == "ERROR" or msg_type == "CRITICAL":
                    color = "red"
                else:
                    color = "magenta"

                formatted = f"[{msg_type}] {payload['msg']}"
                self.logs.append(formatted)
                console.print(f"[{color}]FRIDA:[/{color}] {payload['msg']}")
            else:
                self.logs.append(str(payload))
        elif message["type"] == "error":
            console.print(
                f"[bold red]FRIDA JS ERROR:[/bold red] {message['description']}"
            )

    def run_with_hooks(
        self, target_path, hook_template_name, target_func=None, scan_pattern=None
    ):
        """
        Lance Frida avec une stratégie donnée (Spawn/Attach + Hook).
        Arguments optionnels:
        - target_func: Pour 'trace_api'
        - scan_pattern: Pour 'scan_memory'
        """
        self.logs = []  # Reset logs for the new run
        console.print(
            f"[bold blue]🚀 Lancement dynamique de {target_path}...[/bold blue]"
        )

        try:
            # 1. Spawn Process
            pid = self.device.spawn([target_path])
            # 2. Attach Session
            session = self.device.attach(pid)
        except Exception as e:
            console.print(f"[red]Erreur critique spawn Frida:[/red] {e}")
            return None

        # --- 3. SÉLECTION DU SCRIPT ---
        js_code = ""
        if hook_template_name == "bypass_antidebug":
            js_code = FridaScripts.get_antidebug()
        elif hook_template_name == "trace_api" and target_func:
            js_code = FridaScripts.get_api_tracer(target_func)
        elif hook_template_name == "scan_memory" and scan_pattern:
            js_code = MemoryScanner.get_scan_script(scan_pattern)
        else:
            console.print(
                f"[red]Stratégie inconnue ou arguments manquants : {hook_template_name}[/red]"
            )
            return []

        try:
            # 4. Load Script
            script = session.create_script(js_code)
            script.on("message", self._on_message)
            script.load()

            # 5. Resume and Wait
            self.device.resume(pid)

            console.print("[dim]Analyse en cours (attente 5s)...[/dim]")
            time.sleep(5)  # Temps d'exécution (doit être suffisant pour les hooks)

            # 6. Kill Process
            try:
                self.device.kill(pid)
            except:
                pass

        except Exception as e:
            console.print(f"[red]Erreur runtime:[/red] {e}")

        return self.logs
