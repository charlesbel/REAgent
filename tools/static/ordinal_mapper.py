import os
import shutil
from tools.static.pe_parser import PEParser
from rich.console import Console

console = Console()


class OrdinalMapper:
    def __init__(self):
        # Chemins de recherche étendus (utilisé pour les tests sur Windows)
        self.search_paths = [
            os.getcwd(),  # Dossier courant (prio 1)
            "C:\\Windows\\System32",
            "C:\\Windows\\SysWOW64",
        ]
        # Liste noire pour éviter les erreurs sur les API Sets virtuels de Windows
        self.ignore_prefixes = ["api-ms-win", "ext-ms-win"]

    def _find_dll(self, dll_name):
        """Recherche la DLL exportatrice sur le disque."""
        # 1. Check blacklist
        if any(dll_name.lower().startswith(p) for p in self.ignore_prefixes):
            return "VIRTUAL_API_SET"

        # 2. Recherche disque
        for path in self.search_paths:
            full_path = os.path.join(path, dll_name)
            if os.path.exists(full_path):
                # Utiliser shutil.which() pourrait être plus robuste si dans le PATH
                return full_path
        return None

    def resolve_ordinals(self, target_pe_path):
        """
        Résout les imports par ordinal en scannant les DLLs exportatrices.
        Retourne un dictionnaire de type:
        {"DLL_NAME": {ordinal_id: "RealName"}}
        """
        try:
            target = PEParser(target_pe_path)
            imports = target.get_imports()
        except Exception as e:
            console.print(f"[red]Erreur parsing cible pour ordinals: {e}[/red]")
            return {}

        resolved_map = {}

        # On ne traite que les DLLs qui ont des imports par ordinal
        for dll_name, functions in imports.items():
            ordinals_to_solve = [f["ordinal"] for f in functions if "ordinal" in f]
            if not ordinals_to_solve:
                continue

            dll_path = self._find_dll(dll_name)

            if dll_path == "VIRTUAL_API_SET":
                continue

            if not dll_path:
                console.print(
                    f"[dim yellow][Mapper] DLL introuvable : {dll_name}[/dim yellow]"
                )
                continue

            # Parser la DLL exportatrice
            try:
                # Créer un nouveau parser pour la DLL
                dll_parser = PEParser(dll_path)
                # Récupère {ordinal: {name: ...}}
                exports = dll_parser.get_exports()

                if exports:
                    resolved_map[dll_name] = {}
                    for ord_id in ordinals_to_solve:
                        if ord_id in exports:
                            real_name = exports[ord_id]["name"]
                            resolved_map[dll_name][ord_id] = real_name

            except Exception as e:
                # Souvent des erreurs sur des DLLs systèmes protégées ou corrompues.
                pass

        return resolved_map
