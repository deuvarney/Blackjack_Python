import pygame

from blackjack import cardart
from blackjack.cards import RANKS, SUITS, Card


def test_every_card_is_drawn_differently():
    pygame.init()
    faces = {
        pygame.image.tobytes(cardart.face(Card(rank, suit)), "RGBA")
        for rank in RANKS
        for suit in SUITS
    }
    assert len(faces) == 52
    assert cardart.back().get_size() == cardart.SIZE
