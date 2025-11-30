# tools/static/cleaner.py
import re
from rich.console import Console

console = Console()


class StringExtractor:
    def __init__(self, file_path):
        self.file_path = file_path

    def extract_all(self, min_length=4):
        """
        Extrait les chaînes ASCII et Unicode.
        Retourne une liste des 100 plus intéressantes (les plus longues/lisibles).
        """
        try:
            with open(self.file_path, "rb") as f:
                data = f.read()

            strings = []

            # 1. Regex pour ASCII (caractères imprimables, min 4)
            # b'[\x20-\x7E]{4,}' capture les séquences d'octets lisibles
            ascii_pattern = re.compile(
                b"[\x20-\x7e]{" + str(min_length).encode() + b",}"
            )
            for match in ascii_pattern.finditer(data):
                s = match.group().decode("ascii")
                strings.append(
                    {"type": "ASCII", "value": s, "offset": hex(match.start())}
                )

            # 2. Regex pour Unicode (Wide Char: 'a\x00b\x00')
            # C'est un peu plus complexe, on cherche caractère + null byte
            unicode_pattern = re.compile(
                b"(?:[\x20-\x7e]\x00){" + str(min_length).encode() + b",}"
            )
            for match in unicode_pattern.finditer(data):
                try:
                    s = match.group().decode("utf-16le")
                    strings.append(
                        {"type": "UNICODE", "value": s, "offset": hex(match.start())}
                    )
                except:
                    pass

            # Filtrage heuristique : On enlève le bruit
            # On garde ce qui ressemble à des noms de fichiers, des clés, des URLs
            filtered = [
                s for s in strings if len(s["value"]) > 5 and not s["value"].isspace()
            ]

            console.print(
                f"[cyan]Strings extraites :[/cyan] {len(filtered)} candidates trouvées."
            )
            return filtered[:50]  # On retourne le top 50 pour ne pas noyer le LLM

        except Exception as e:
            console.print(f"[red]Erreur extraction strings :[/red] {e}")
            return []
