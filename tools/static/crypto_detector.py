# tools/static/crypto_detector.py
import yara
import os
from rich.console import Console

console = Console()


class CryptoDetector:
    def __init__(self):
        # Règles YARA embarquées pour éviter les dépendances externes
        # Détecte les constantes classiques (S-Boxes, Initial Vectors)
        self.rules_source = """
        rule MD5_Constants {
            meta:
                description = "MD5 Initial Constants"
            strings:
                $c1 = { 78 A4 6A D7 } 
                $c2 = { 56 B7 C7 E8 }
                $c3 = { DB 70 20 24 }
                $c4 = { 10 32 54 76 }
            condition:
                any of them
        }
        rule SHA256_Constants {
            meta:
                description = "SHA256 Constants"
            strings:
                $k1 = { 42 8A 2F 98 }
                $k2 = { 71 37 44 91 }
                $k3 = { B5 C0 FB CF }
            condition:
                any of them
        }
        rule AES_Sbox {
            meta:
                description = "AES Rijndael S-Box"
            strings:
                $sbox = { 63 7C 77 7B F2 6B 6F C5 30 01 67 2B FE D7 AB 76 }
            condition:
                $sbox
        }
        rule Base64_Table {
            meta:
                description = "Base64 Index Table"
            strings:
                $table = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
            condition:
                $table
        }
        """
        try:
            self.rules = yara.compile(source=self.rules_source)
        except Exception as e:
            console.print(f"[red]Erreur compilation YARA: {e}[/red]")
            self.rules = None

    def scan(self, file_path):
        """Retourne une liste des algos détectés."""
        if not self.rules:
            return []

        try:
            matches = self.rules.match(file_path)
            results = [m.rule for m in matches]
            if results:
                console.print(
                    f"[bold magenta]🔐 Crypto Détectée : {', '.join(results)}[/bold magenta]"
                )
            return results
        except Exception as e:
            console.print(f"[red]Erreur Scan Crypto: {e}[/red]")
            return []
