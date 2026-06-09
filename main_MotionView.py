"""
MotionView - pygame-ce Hello World window
"""
import sys
import pygame

from core.config import APP_NAME, APP_VERSION

WIDTH, HEIGHT = 800, 600


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption(f"{APP_NAME}  v{APP_VERSION}")
    font = pygame.font.SysFont(None, 64)
    text = font.render("Hello, World!", True, (240, 240, 240))
    rect = text.get_rect(center=(WIDTH // 2, HEIGHT // 2))

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        screen.fill((30, 30, 30))
        screen.blit(text, rect)
        pygame.display.flip()

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
