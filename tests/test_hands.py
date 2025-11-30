from tools.static.patcher import BinaryPatcher
from tools.dynamic.debugger_ctl import DynamicEngine
import os

# Cible : Notepad
target = "C:\\Windows\\System32\\notepad.exe"
# Copie locale pour avoir les droits d'écriture
local_target = "notepad_test.exe"

import shutil

shutil.copy2(target, local_target)

print("--- TEST 1: PATCHER ---")
patcher = BinaryPatcher(local_target)
# Patch idiot pour le test: On écrit des NOPs (0x90) à l'Entry Point
# Note: Ceci va probablement casser l'exe, mais valide que l'écriture fonctionne.
# On prend une adresse fictive relative à l'image base pour le test.
# Pour un vrai test, il faudrait parser l'EP. Supposons offset 0x1000 pour le test d'écriture.
# (Le patcher gère la conversion, mais sans l'adresse de base exacte, on teste juste la mécanique)
# Pour ce test, le patcher va rater si l'adresse est hors bornes, c'est pas grave.
# On va plutôt tester la création du fichier.
patcher.apply_patch("0x140001000", b"\x90\x90")

print("\n--- TEST 2: DYNAMIQUE (FRIDA) ---")
engine = DynamicEngine()
# On trace CreateFileW qui est forcément utilisé par Notepad au démarrage (pour charger des configs ou autre)
logs = engine.run_with_hooks(local_target, "trace_api", "CreateFileW")

print("\n--- RÉSULTATS DYNAMIQUES ---")
for log in logs:
    print(log)

# Nettoyage
try:
    os.remove(local_target)
    if os.path.exists("notepad_test_patched.exe"):
        os.remove("notepad_test_patched.exe")
except:
    pass
