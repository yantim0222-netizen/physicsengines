import math
import pygame as pg


def polygon_point_generator(centre, radius, sides):
    points = []
    for i in range(sides):
        angle = (2 * math.pi * i) / sides

        # Cast to int for clean pixel coordinates
        point_x = int(centre[0] + (radius * math.cos(angle)))
        point_y = int(centre[1] + (radius * math.sin(angle)))

        # Append as a tuple, which Pygame loves
        points.append((point_x, point_y))

    return points


if __name__ == "__main__":
    pg.init()
    running = True
    centre = (400, 300)
    radius = 50
    sides = 12
    polygon = polygon_point_generator(centre, radius, sides)
    screen = pg.display.set_mode((800, 600))
    pg.display.set_caption("Polygon Point Generator")
    print (polygon)
    while running:
        for event in pg.event.get():
            if event.type == pg.QUIT:
                running = False
        screen.fill((255, 255, 255))
        pg.draw.polygon(screen, (220, 220, 220), polygon)
        pg.draw.polygon(screen, (0, 0, 0), polygon, width=2)
        pg.display.flip()
pg.quit()