import pefile
import shutil
import os
from rich.console import Console

console = Console()


class BinaryPatcher:
    def __init__(self, file_path):
        self.original_path = file_path
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"{file_path} not found")

    def apply_patch(
        self, va_address, new_bytes, output_dir=None
    ):  # <--- Nouvel argument
        """
        Applique un patch et sauvegarde dans output_dir (ou dossier courant par défaut).
        """
        # Nom du fichier original
        filename = os.path.basename(self.original_path)
        base, ext = os.path.splitext(filename)

        # Définition du chemin de sortie
        if output_dir:
            if not os.path.exists(output_dir):
                os.makedirs(output_dir, exist_ok=True)
            patched_path = os.path.join(output_dir, f"{base}_patched{ext}")
        else:
            patched_path = os.path.abspath(f"{base}_patched{ext}")

        # On travaille sur une copie
        if not os.path.exists(patched_path):
            try:
                shutil.copyfile(self.original_path, patched_path)
            except Exception as e:
                console.print(f"[red]Erreur copie vers {patched_path}: {e}[/red]")
                return None

        try:
            pe = pefile.PE(patched_path)

            if isinstance(va_address, str):
                va_address = int(va_address, 16)

            # Gestion relative / absolue
            if not hasattr(pe, "OPTIONAL_HEADER"):
                return None

            if va_address < pe.OPTIONAL_HEADER.ImageBase:
                va_address += pe.OPTIONAL_HEADER.ImageBase

            rva = va_address - pe.OPTIONAL_HEADER.ImageBase

            try:
                offset = pe.get_offset_from_rva(rva)
            except:
                console.print(f"[red]Adresse invalide: {hex(va_address)}[/red]")
                return None

            console.print(
                f"[cyan]Patching:[/cyan] VA {hex(va_address)} -> Offset {hex(offset)}"
            )

            pe.set_bytes_at_offset(offset, new_bytes)
            pe.write(patched_path)
            pe.close()

            console.print(
                f"[bold green]Succès ![/bold green] Fichier généré : {patched_path}"
            )
            return patched_path

        except Exception as e:
            console.print(f"[bold red]Erreur de patching :[/bold red] {e}")
            return None
