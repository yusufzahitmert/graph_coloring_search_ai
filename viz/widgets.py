"""Petits composants d'interface Pygame : bouton et sélecteur numérique (−/+)."""
import pygame

from .drawing import THEME, draw_text


def _value(x):
    """Permet de passer soit une valeur, soit une fonction sans argument."""
    return x() if callable(x) else x


class Button:
    def __init__(self, rect, label, on_click, enabled=True, active=False, tooltip=None):
        self.rect = pygame.Rect(rect)
        self.label = label          # texte ou fonction renvoyant le texte
        self.on_click = on_click
        self.enabled = enabled      # booléen ou fonction
        self.active = active        # bouton « enfoncé » (mode courant, lecture en cours...)

    def handle(self, event):
        """Renvoie True si l'événement a été consommé par ce bouton."""
        if (event.type == pygame.MOUSEBUTTONDOWN and event.button == 1
                and self.rect.collidepoint(event.pos)):
            if _value(self.enabled):
                self.on_click()
            return True
        return False

    def draw(self, surf, font):
        enabled = _value(self.enabled)
        hover = enabled and self.rect.collidepoint(pygame.mouse.get_pos())
        if not enabled:
            bg = THEME["button_off"]
        elif _value(self.active):
            bg = THEME["button_active"]
        else:
            bg = THEME["button_hover"] if hover else THEME["button"]
        pygame.draw.rect(surf, bg, self.rect, border_radius=5)
        pygame.draw.rect(surf, THEME["border"], self.rect, 1, border_radius=5)
        color = THEME["text"] if enabled else THEME["text_dim"]
        draw_text(surf, _value(self.label), font, color, self.rect.center, anchor="center")


class Stepper:
    """Libellé + [−] valeur [+] ; on_change(+1 / −1) modifie la valeur."""

    def __init__(self, x, y, width, label, get_text, on_change, enabled=True, height=26):
        self.label = label
        self.get_text = get_text
        self.enabled = enabled
        self.pos = (x, y + height // 2)
        bw = height
        right = x + width
        self.minus = Button((right - 3 * bw - 50, y, bw, height), "−",
                            lambda: on_change(-1), enabled)
        self.plus = Button((right - bw, y, bw, height), "+", lambda: on_change(+1), enabled)
        self.value_center = ((self.minus.rect.right + self.plus.rect.left) // 2, y + height // 2)

    def handle(self, event):
        return self.minus.handle(event) or self.plus.handle(event)

    def draw(self, surf, font):
        draw_text(surf, self.label, font, THEME["text"], self.pos, anchor="midleft")
        self.minus.draw(surf, font)
        self.plus.draw(surf, font)
        color = THEME["text"] if _value(self.enabled) else THEME["text_dim"]
        draw_text(surf, self.get_text(), font, color, self.value_center, anchor="center")


class Choice:
    """Libellé + bouton qui fait défiler une liste de valeurs."""

    def __init__(self, x, y, width, label, get_text, on_next, enabled=True, height=26):
        self.label = label
        self.pos = (x, y + height // 2)
        bw = 180
        self.button = Button((x + width - bw, y, bw, height), lambda: get_text() + "  ›",
                             on_next, enabled)

    def handle(self, event):
        return self.button.handle(event)

    def draw(self, surf, font):
        draw_text(surf, self.label, font, THEME["text"], self.pos, anchor="midleft")
        self.button.draw(surf, font)
