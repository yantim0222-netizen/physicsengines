
import threading
import pygame as pg
pg.init()

class Circle:
    def __init__(self, x, y, x_speed, y_speed, radius):
        self.x = x
        self.y = y
        self.x_speed = x_speed
        self.y_speed = y_speed
        self.radius = radius

    def draw(self):
        pg.draw.circle(scr, (255, 255, 255), (self.x, self.y), self.radius, 1)

    def update_pos(self):
        self.x += self.x_speed
        self.y += self.y_speed

def draw_screen(screen, color):
    screen.fill(color)

def quit_game():
    for event in pg.event.get():
        if event.type == pg.QUIT:
            return True
    return False

def circle_gen(circle):
    circle.draw()
    circle.update_pos()

def everything_draw():
    while True:
        circle_gen(circle1)


if __name__ == "__main__":
    FPS = 60
    scr_x = 1000
    scr_y = 600
    scr = pg.display.set_mode((scr_x, scr_y))
    circle1 = Circle(0, 0, 1, 0.6, 20)
    running = True
    clock = pg.time.Clock()
    thread1 = threading.Thread(target=everything_draw)
    thread1.daemon=True
    thread1.start()
    #drawThread = threading.Thread(target=circle_draw(circle1))
    #drawThread.start()
    while running:
        running = not quit_game()
        draw_screen(scr, (255, 255, 255))
        pg.display.flip()
        clock.tick(FPS)
    pg.quit()


