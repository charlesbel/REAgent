from tools.static.pe_parser import PEParser
from tools.static.ordinal_mapper import OrdinalMapper
import sys

# Utilisons un exécutable système standard qui a souvent des ordinals ou au moins des imports
target = "C:\\Windows\\System32\\notepad.exe"

print(f"--- Analyse de {target} ---")
parser = PEParser(target)
info = parser.get_basic_info()
print(f"Info: {info}")

print("\n--- Résolution Ordinals ---")
mapper = OrdinalMapper()
resolved = mapper.resolve_ordinals(target)

if resolved:
    print("Succès ! Ordinals résolus :")
    print(resolved)
else:
    print(
        "Pas d'imports par ordinal trouvés dans ce fichier (c'est normal pour Notepad récent), mais le code a tourné."
    )
