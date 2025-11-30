import yaml
import json
import os
from llama_cpp import Llama
from rich.console import Console

console = Console()


class RELLM:
    _instance = None  # Variable de classe pour stocker l'instance unique
    _llm_model = None  # Le modèle Llama chargé

    def __new__(cls):
        # Implémentation du pattern Singleton
        if cls._instance is None:
            cls._instance = super(RELLM, cls).__new__(cls)
            cls._instance._initialize_model()
        return cls._instance

    def _initialize_model(self):
        """Charge le modèle une seule fois."""
        self.config = self._load_config()
        model_path = self.config["llm"]["model_path"]

        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Modèle introuvable : {model_path}")

        console.print(
            f"[bold blue]⚡ Chargement du modèle (Singleton): {os.path.basename(model_path)}...[/bold blue]"
        )

        # Chargement unique
        RELLM._llm_model = Llama(
            model_path=model_path,
            n_ctx=self.config["llm"]["n_ctx"],
            n_gpu_layers=self.config["llm"]["n_gpu_layers"],
            verbose=False,
        )

    def _load_config(self):
        with open("config.yaml", "r") as f:
            return yaml.safe_load(f)

    @property
    def llm(self):
        return RELLM._llm_model

    def generate(self, prompt, stop=None, max_tokens=1024):
        stop_words = stop or ["Observation:", "User:", "###", "AGENT:", "<|EOT|>"]
        output = self.llm(
            prompt,
            max_tokens=max_tokens,
            stop=stop_words,
            echo=False,
            temperature=self.config["llm"]["temperature"],
        )
        return output["choices"][0]["text"].strip()

    def generate_json(self, prompt):
        json_prompt = f"{prompt}\n\nRETURN ONLY VALID JSON:"
        response = self.generate(json_prompt, max_tokens=1024)
        try:
            start_index = response.find("{")
            if start_index == -1:
                return {}
            bracket_count = 0
            for i, char in enumerate(response[start_index:], start=start_index):
                if char == "{":
                    bracket_count += 1
                elif char == "}":
                    bracket_count -= 1
                if bracket_count == 0:
                    json_str = response[start_index : i + 1]
                    return json.loads(json_str)
            return {}
        except json.JSONDecodeError:
            return {}


if __name__ == "__main__":
    # Test Singleton
    b1 = RELLM()
    b2 = RELLM()
    print(f"Même instance ? {b1 is b2}")  # Doit afficher True
