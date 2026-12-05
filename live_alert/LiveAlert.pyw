"""LiveAlert TikTok — double-clique sur ce fichier pour démarrer l'icône.

Extension .pyw : aucune fenêtre noire ne s'ouvre. Pour une version « avec
console » (utile pour lire les messages), utilise 2-Diagnostic.bat.

Aucun réglage ici : tout se passe dans config.json, channels.txt et le menu
de l'icône.
"""

import os
import sys

DOSSIER = os.path.dirname(os.path.abspath(__file__))

# Permet à Python de trouver le dossier "livealert" quel que soit le dossier
# courant (double-clic, raccourci du Bureau, démarrage automatique...).
os.chdir(DOSSIER)
sys.path.insert(0, DOSSIER)


def _erreur(message: str) -> None:
    """Sous pythonw il n'y a pas de console : on prévient par une boîte."""
    try:
        import ctypes

        ctypes.windll.user32.MessageBoxW(
            None, message, "LiveAlert TikTok", 0x30  # icône d'avertissement
        )
    except Exception:
        print(message)


try:
    from livealert.cli import main
except Exception as exc:  # bibliothèques manquantes ou installation incomplète
    _erreur(
        "LiveAlert ne peut pas démarrer :\n\n"
        f"{type(exc).__name__} : {exc}\n\n"
        "Lance « 1-Installer.bat » (double-clic), puis réessaie."
    )
    raise SystemExit(1)

if __name__ == "__main__":
    try:
        raise SystemExit(main(sys.argv[1:]))
    except SystemExit:
        raise
    except Exception as exc:
        _erreur(
            f"Erreur inattendue :\n\n{type(exc).__name__} : {exc}\n\n"
            "Détails dans livealert.log"
        )
        raise SystemExit(1)
