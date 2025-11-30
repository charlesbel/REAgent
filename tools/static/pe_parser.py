import pefile
import os


class PEParser:
    def __init__(self, file_path):
        self.file_path = file_path
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"{file_path} not found")

        try:
            self.pe = pefile.PE(file_path)
            # Optimisation: fast_load=True permet de ne pas tout parser si on veut juste les headers
            # mais ici on veut tout.
        except Exception as e:
            raise ValueError(f"Invalid PE file: {e}")

    def get_basic_info(self):
        """Retourne l'architecture, le type et l'Entry Point."""
        is_64 = self.pe.FILE_HEADER.Machine == 0x8664
        is_dll = (self.pe.FILE_HEADER.Characteristics & 0x2000) != 0

        # Calcul de l'adresse physique (Offset) de l'Entry Point si possible
        ep_rva = self.pe.OPTIONAL_HEADER.AddressOfEntryPoint
        ep_va = ep_rva + self.pe.OPTIONAL_HEADER.ImageBase

        return {
            "arch": "x64" if is_64 else "x86",
            "type": "DLL" if is_dll else "EXE",
            "entry_point_rva": hex(ep_rva),
            "entry_point_va": hex(ep_va),
            "image_base": hex(self.pe.OPTIONAL_HEADER.ImageBase),
            "sections": len(self.pe.sections),
        }

    def get_imports(self):
        """Récupère les imports (DLLs et Fonctions) de manière robuste."""
        imports = {}
        if not hasattr(self.pe, "DIRECTORY_ENTRY_IMPORT"):
            return imports

        for entry in self.pe.DIRECTORY_ENTRY_IMPORT:
            dll_name = entry.dll.decode("utf-8", "ignore")
            funcs = []
            for imp in entry.imports:
                addr = hex(imp.address) if imp.address else "0x0"
                if imp.name:
                    funcs.append(
                        {"name": imp.name.decode("utf-8", "ignore"), "address": addr}
                    )
                else:
                    # Import by Ordinal
                    funcs.append(
                        {
                            "ordinal": imp.ordinal,
                            "address": addr,
                            "name": f"ORD_{imp.ordinal}",  # Placeholder pour le mapper
                        }
                    )
            imports[dll_name] = funcs
        return imports

    def get_exports(self):
        """
        Récupère les exports. CRUCIAL pour analyser les DLLs cibles
        et résoudre les ordinals des autres fichiers.
        """
        exports = {}
        if not hasattr(self.pe, "DIRECTORY_ENTRY_EXPORT"):
            return exports

        for exp in self.pe.DIRECTORY_ENTRY_EXPORT.symbols:
            # Gère les cas où l'export n'a pas de nom (ordinal only)
            name = (
                exp.name.decode("utf-8", "ignore") if exp.name else f"ORD_{exp.ordinal}"
            )
            exports[exp.ordinal] = {
                "name": name,
                "address": hex(self.pe.OPTIONAL_HEADER.ImageBase + exp.address),
            }
        return exports

    def get_sections_info(self):
        """Récupère des infos sur les sections pour la détection de packer."""
        sections = []
        for section in self.pe.sections:
            name = section.Name.decode("utf-8", "ignore").strip("\x00")
            sections.append(
                {
                    "name": name,
                    "virtual_size": hex(section.Misc_VirtualSize),
                    "raw_size": hex(section.SizeOfRawData),
                    "entropy": section.get_entropy(),  # Utile pour détecter compression/chiffrement
                }
            )
        return sections
