# -*- coding: utf-8 -*-
# Ce script est exécuté par Ghidra Headless. Les variables comme 'currentProgram' sont globales.
import ghidra.app.decompiler.DecompInterface as DecompInterface
import ghidra.util.task.ConsoleTaskMonitor as ConsoleTaskMonitor
import json
import re

# Définition pour rendre le script portable
# Import nécessaire pour accéder aux types Ghidra
from ghidra.program.model.listing import CodeUnit
from ghidra.program.model.symbol import Reference


def get_target_function(name):
    """Récupère l'objet Function Ghidra par nom ou adresse."""
    # 1. Entry Point
    if name == "entry":
        # Itérateur sur les entry points définis
        ep_iter = currentProgram.getSymbolTable().getExternalEntryPointIterator()
        if ep_iter.hasNext():
            ep = ep_iter.next()
            return getFunctionAt(ep)

        # Fallback : Première fonction trouvée
        func = getFirstFunction()
        if func:
            return func

    # 2. Nom exact
    l = getGlobalFunctions(name)
    if l:
        return l[0]

    # 3. Adresse
    if name.startswith("0x"):
        try:
            addr = toAddr(name)
            return getFunctionAt(addr)
        except:
            pass
    return None


def extract_strings_and_apis(function, monitor):
    """Extrait les références aux chaînes de caractères et aux APIs pour donner du contexte au LLM."""
    strings = set()
    apis = set()

    listing = currentProgram.getListing()

    # Itération sur toutes les adresses occupées par la fonction
    it = listing.getCodeUnits(function.getBody(), True)
    while it.hasNext():
        cu = it.next()

        # Récupération des références sortantes (où va cette instruction)
        refs = cu.getReferencesFrom()
        for ref in refs:
            # Récupérer l'adresse de destination
            dest_addr = ref.getToAddress()

            # 1. Strings (références à des données dans la section .data)
            data = listing.getDataAt(dest_addr)
            if data and data.getMnemonicString() in ["string", "unicode"]:
                s = data.getDefaultValueRepresentation()
                if len(s) > 3 and len(s) < 100:
                    # Nettoyage simple des guillemets
                    strings.add(s.strip("\"'"))

            # 2. API/Appels Externes
            symbol = currentProgram.getSymbolTable().getSymbol(dest_addr)
            if symbol and symbol.isExternal():
                # On filtre les noms d'API, par exemple: kernel32.dll::CreateFileW
                apis.add(symbol.getName())

    return list(strings)[:10], list(apis)[:10]  # Limite pour le contexte LLM


def main():
    args = getScriptArgs()
    target_name = args[0] if len(args) > 0 else "entry"
    output_file = args[1] if len(args) > 1 else "ghidra_result.json"

    # L'argument 3 contrôle l'analyse profonde (passé par GhidraBridge)
    deep_analysis = args[2] == "deep" if len(args) > 2 else False

    result = {}

    try:
        func = get_target_function(target_name)

        if func:
            decomp = DecompInterface()
            decomp.openProgram(currentProgram)
            monitor = ConsoleTaskMonitor()

            # 1. Décompilation de la cible principale
            res = decomp.decompileFunction(func, 0, monitor)

            if res and res.decompileCompleted():
                c_code = res.getDecompiledFunction().getC()

                # 2. Extraction du Contexte (Strings/APIs)
                strings, apis = extract_strings_and_apis(func, monitor)

                # 3. Récupération des fonctions appelées
                called_functions_list = []
                children_code = ""

                called_funcs = func.getCalledFunctions(monitor)

                for callee in called_funcs:
                    called_functions_list.append(
                        {
                            "name": callee.getName(),
                            "address": str(callee.getEntryPoint()),
                        }
                    )

                # 4. DEEP PEEK (Analyse des enfants si c'est l'Entry Point)
                if deep_analysis:
                    count = 0
                    for callee in called_funcs:
                        if (
                            count >= 3
                        ):  # Limite à 3 enfants pour ne pas exploser le contexte
                            break

                        # On décompile l'enfant
                        child_res = decomp.decompileFunction(callee, 0, monitor)
                        if child_res and child_res.decompileCompleted():
                            child_c = child_res.getDecompiledFunction().getC()
                            children_code += (
                                "\n\n// --- DEEP ANALYSIS CHILD: "
                                + callee.getName()
                                + " ---\n"
                            )
                            # On limite le code des enfants à 500 chars pour le contexte
                            children_code += child_c[:500]
                        count += 1

                # 5. Construction du résultat
                result = {
                    "name": func.getName(),
                    "address": str(func.getEntryPoint()),
                    "signature": str(res.getDecompiledFunction().getSignature()),
                    "code": c_code,
                    "calls": called_functions_list,
                    "strings_ref": strings,  # NOUVEAU
                    "apis_ref": apis,  # NOUVEAU
                    "children_context": children_code,
                }
            else:
                result = {"error": "Decompilation failed (TIMEOUT or Error)"}
        else:
            result = {"error": "Function not found: " + str(target_name)}

    except Exception as e:
        # Capture des erreurs Python/Java
        result = {"error": "Script Exception: " + str(e)}

    # Écriture atomique du JSON
    with open(output_file, "w") as f:
        # Utiliser json.dump pour une sortie JSON propre
        json.dump(result, f, indent=2)


if __name__ == "__main__":
    main()
