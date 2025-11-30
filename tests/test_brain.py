from core.llm_engine import RELLM
from core.prompts import SYSTEM_PROMPT


def test():
    print("--- Démarrage du test Cerveau ---")

    # 1. Instanciation
    try:
        brain = RELLM()
    except Exception as e:
        print(f"FATAL: Impossible de charger le modèle. {e}")
        return

    # 2. Test simple (Code)
    print("\n[Test 1] Question simple ASM...")
    prompt = f"{SYSTEM_PROMPT}\n\nUSER: Explain briefly what 'XOR EAX, EAX' does in x86 assembly.\nAGENT:"
    response = brain.generate(prompt)
    print(f"--> Réponse :\n{response}")

    # 3. Test structure (JSON)
    print("\n[Test 2] Génération JSON...")
    prompt_json = f"{SYSTEM_PROMPT}\n\nUSER: Analyze this intention: 'I want to find the license key verification'. Return a JSON plan.\nAGENT:"
    response_json = brain.generate_json(prompt_json)
    print(f"--> Réponse JSON détectée : {response_json}")

    if isinstance(response_json, dict) and len(response_json) > 0:
        print("\n[SUCCÈS] Le cerveau est opérationnel et capable de raisonner !")
    else:
        print(
            "\n[WARN] Le JSON n'est pas sorti correctement (peut nécessiter tuning du prompt)."
        )


if __name__ == "__main__":
    test()
