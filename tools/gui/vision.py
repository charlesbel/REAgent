# tools/gui/vision.py
import pytesseract
import cv2
import numpy as np
import mss
import mss.tools
from PIL import Image
from rich.console import Console
import os
import time

console = Console()


class VisionSystem:
    def __init__(self):
        # Initialisation MSS pour les captures rapides
        self.sct = mss.mss()

    def _preprocess_image(self, pil_image):
        """Pipeline OpenCV : Gris -> Binarisation."""
        try:
            # Convertir PIL en format OpenCV (Bande passante BGRA/BGR)
            open_cv_image = np.array(pil_image)

            # Gérer la conversion (si Pywinauto donne du RGB ou BGRA)
            if open_cv_image.shape[2] == 4:  # RGBA/BGRA
                # Convertir BGRA en BGR (standard OpenCV)
                open_cv_image = cv2.cvtColor(open_cv_image, cv2.COLOR_BGRA2BGR)
            elif open_cv_image.shape[2] == 3 and pil_image.mode == "RGB":
                # Convertir RGB (PIL) en BGR (OpenCV)
                open_cv_image = open_cv_image[:, :, ::-1].copy()

            gray = cv2.cvtColor(open_cv_image, cv2.COLOR_BGR2GRAY)
            # Binarisation OTSU pour améliorer la lisibilité des textes
            _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            return Image.fromarray(thresh)
        except Exception as e:
            # En cas d'échec du pré-traitement, retourner l'image originale
            console.print(
                f"[yellow]Vision Warning: OpenCV preprocess failed ({e})[/yellow]"
            )
            return pil_image

    def capture_entire_screen(self, save_path=None):
        """
        UTILISATION DE MSS : Capture tout l'écran instantanément.
        """
        try:
            # Capture du moniteur 1 (index 1)
            monitor = self.sct.monitors[1]
            sct_img = self.sct.grab(monitor)

            # Conversion en PIL pour compatibilité avec le reste du code
            img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")

            if save_path:
                img.save(save_path)

            return img
        except Exception as e:
            console.print(f"[red]Erreur MSS Screen Capture: {e}[/red]")
            return None

    def find_text_on_image(self, image_input, target_text):
        """Cherche des coordonnées précises pour CLIQUER (PSM 11)."""
        try:
            if isinstance(image_input, str):
                img = Image.open(image_input)
            else:
                img = image_input

            processed_img = self._preprocess_image(img)

            # PSM 11: Sparse text. Find as much text as possible in no particular order.
            custom_config = r"--oem 3 --psm 11"
            data = pytesseract.image_to_data(
                processed_img, config=custom_config, output_type=pytesseract.Output.DICT
            )

            n_boxes = len(data["level"])

            for i in range(n_boxes):
                text = data["text"][i].lower()
                if not text.strip():
                    continue

                # Vérifie si le texte cible est contenu dans un mot ou une phrase détectée
                if target_text.lower() in text:
                    (x, y, w, h) = (
                        data["left"][i],
                        data["top"][i],
                        data["width"][i],
                        data["height"][i],
                    )
                    # Retourne le centre des coordonnées de l'élément trouvé
                    return (x + (w // 2), y + (h // 2))
            return None
        except Exception as e:
            console.print(f"[red]Erreur Vision (Find): {e}[/red]")
            return None

    def scan_full_window(self, pil_image, save_path=None):
        """Scanne toute l'image (OCR) pour lecture contextuelle (PSM 3)."""
        try:
            if save_path:
                pil_image.save(save_path)

            processed_img = self._preprocess_image(pil_image)
            # PSM 3: Fully automatic page segmentation (good for full page scan)
            text = pytesseract.image_to_string(processed_img, config=r"--oem 3 --psm 3")
            lines = [line.strip() for line in text.splitlines() if line.strip()]
            return lines
        except Exception as e:
            console.print(f"[red]Erreur Vision (Scan): {e}[/red]")
            return []
