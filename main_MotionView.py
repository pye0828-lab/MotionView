"""
MotionView - pygame-ce pinball
Ball bounces off walls and paddle; arrow keys move the paddle.
"""
import sys
import random
import pygame

from core.config import APP_NAME, APP_VERSION

WIDTH, HEIGHT = 800, 600
PADDLE_SPEED = 8
BALL_SPEED = 4


def reset_ball(ball):
    ball.center = (WIDTH // 2, HEIGHT // 2)
    return random.choice([-BALL_SPEED, BALL_SPEED]), -BALL_SPEED


def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption(f"{APP_NAME}  v{APP_VERSION} - Pinball")
    clock = pygame.time.Clock()

    ball = pygame.Rect(0, 0, 20, 20)
    vx, vy = reset_ball(ball)
    paddle = pygame.Rect(WIDTH // 2 - 60, HEIGHT - 30, 120, 15)

    running = True
    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

        keys = pygame.key.get_pressed()
        if keys[pygame.K_LEFT]:
            paddle.x -= PADDLE_SPEED
        if keys[pygame.K_RIGHT]:
            paddle.x += PADDLE_SPEED
        paddle.clamp_ip(screen.get_rect())

        ball.x += vx
        ball.y += vy
        if ball.left <= 0 or ball.right >= WIDTH:
            vx = -vx
        if ball.top <= 0:
            vy = -vy
        if ball.colliderect(paddle) and vy > 0:
            vy = -vy
        if ball.top > HEIGHT:
            vx, vy = reset_ball(ball)

        screen.fill((30, 30, 30))
        pygame.draw.ellipse(screen, (240, 240, 240), ball)
        pygame.draw.rect(screen, (100, 180, 255), paddle)
        pygame.display.flip()
        clock.tick(60)

    pygame.quit()
    sys.exit()


if __name__ == "__main__":
    main()
