"""Contrôles automatiques des choix éditoriaux proposés par l'IA.

Règle 6 : aucun avis, chiffre, label, certification ou ancienneté inventé. Les textes
éditoriaux ne doivent donc contenir ni chiffre, ni promesse vérifiable.
Qualité : contraste AA entre le texte et le fond, et entre l'accent et le fond.
"""

from __future__ import annotations

import re

_HEX = re.compile(r"#[0-9a-fA-F]{6}")
# Mots qui annoncent un fait invérifiable (avis, ancienneté, label, superlatif).
_INTERDITS = re.compile(
    r"\b(avis|[ée]toiles?|note|clients? satisfaits?|depuis|ans|ann[ée]es?|exp[ée]rience|"
    r"certifi[ée]e?s?|label|agr[ée][ée]e?s?|dipl[ôo]m[ée]e?s?|n°\s*1|num[ée]ro un|meilleure?s?|"
    r"leader|r[ée]f[ée]rence|garanti[es]?|qualit[ée] sup[ée]rieure)\b",
    re.IGNORECASE,
)
TEXTES = ("titre", "sous_titre", "appel_action")
LONGUEURS_MAX = {"titre": 60, "sous_titre": 140, "appel_action": 30}


def _luminance(hexa: str) -> float:
    canaux = [int(hexa[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canaux]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contraste(a: str, b: str) -> float:
    """Rapport de contraste WCAG entre deux couleurs « #rrggbb »."""
    clair, sombre = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (clair + 0.05) / (sombre + 0.05)


def erreurs_editorial(editorial: dict, familles: tuple[str, ...]) -> list[str]:
    """Liste des problèmes ; vide si l'éditorial est acceptable."""
    erreurs: list[str] = []
    if editorial.get("famille") not in familles:
        erreurs.append(f"famille inconnue : {editorial.get('famille')!r}")

    palette = editorial.get("palette") or {}
    couleurs = {k: palette.get(k, "") for k in ("fond", "texte", "accent")}
    mal_formees = [k for k, v in couleurs.items() if not _HEX.fullmatch(str(v))]
    if mal_formees:
        erreurs.append(f"couleurs mal formées : {', '.join(mal_formees)}")
    else:
        if contraste(couleurs["texte"], couleurs["fond"]) < 4.5:
            erreurs.append("contraste texte/fond sous 4,5:1 (AA)")
        if contraste(couleurs["accent"], couleurs["fond"]) < 3:
            erreurs.append("contraste accent/fond sous 3:1 (AA, grands éléments)")

    for champ in TEXTES:
        texte = str(editorial.get(champ) or "").strip()
        if not texte:
            erreurs.append(f"{champ} vide")
            continue
        if len(texte) > LONGUEURS_MAX[champ]:
            erreurs.append(f"{champ} trop long ({len(texte)} > {LONGUEURS_MAX[champ]})")
        if re.search(r"\d", texte):
            erreurs.append(f"{champ} contient un chiffre")
        trouve = _INTERDITS.search(texte)
        if trouve:
            erreurs.append(f"{champ} contient « {trouve.group(0)} », invérifiable")
    return erreurs
