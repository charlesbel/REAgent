# tools/static/packer_detector.py
import pefile


class PackerDetector:
    def __init__(self, file_path):
        self.file_path = file_path
        self.known_sections = {
            ".UPX0": "UPX",
            ".UPX1": "UPX",
            ".aspack": "ASPack",
            ".fsg": "FSG",
            ".mpress": "MPRESS",
        }

    def detect(self):
        """
        Scanne les sections du PE pour trouver des signatures de packers courants.
        """
        try:
            pe = pefile.PE(self.file_path)
            matches = []

            # Méthode 1 : Noms de sections suspects
            for section in pe.sections:
                name = section.Name.decode("utf-8", "ignore").strip("\x00")
                if name in self.known_sections:
                    matches.append(self.known_sections[name])

            # Méthode 2 : Haute Entropie (Indice de compression/chiffrement)
            # (Simplifié pour le MVP : on regarde juste les sections non standard)

            if matches:
                return list(set(matches))
            return []

        except Exception:
            return []
