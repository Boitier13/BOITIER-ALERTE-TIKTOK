"""Icône de la zone de notification, dessinée à la volée (aucun fichier requis)."""

from __future__ import annotations

from pathlib import Path

COLORS = {
    "idle": (46, 160, 67),  # vert : la surveillance tourne
    "live": (229, 57, 53),  # rouge : quelqu'un est en direct
    "paused": (130, 130, 130),  # gris : en pause
    "error": (245, 140, 0),  # orange : TikTok bloque / erreurs
}


def make_icon(state: str = "idle", size: int = 64):
    """Retourne une image PIL carrée : pastille colorée + triangle "lecture"."""
    from PIL import Image, ImageDraw

    image = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    color = COLORS.get(state, COLORS["idle"])

    margin = max(1, size // 16)
    draw.rounded_rectangle(
        (margin, margin, size - margin, size - margin),
        radius=size // 4,
        fill=color + (255,),
    )

    # Triangle "lecture" blanc, centré.
    cx, cy = size / 2, size / 2
    half = size * 0.22
    draw.polygon(
        [(cx - half * 0.7, cy - half), (cx - half * 0.7, cy + half), (cx + half, cy)],
        fill=(255, 255, 255, 245),
    )
    return image


def write_png(path, state: str = "idle", size: int = 96) -> bool:
    """Écrit l'image utilisée dans les notifications (PNG, pas ICO)."""
    try:
        path = Path(path)
        image = make_icon(state, size=size)
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(path, format="PNG")
        return True
    except Exception:
        return False


def write_ico(path) -> bool:
    """Écrit une vraie icône .ico (fenêtre, raccourcis, exécutable)."""
    try:
        path = Path(path)
        image = make_icon("idle", size=256)
        path.parent.mkdir(parents=True, exist_ok=True)
        image.save(
            path,
            format="ICO",
            sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (256, 256)],
        )
        return True
    except Exception:
        return False
