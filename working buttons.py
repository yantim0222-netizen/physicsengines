import pygame as pg
pg.init()
scr_width = 800
scr_height = 600
scr = pg.display.set_mode((scr_width, scr_height))
fps = 60
clock = pg.time.Clock()
font = pg.font.Font('freesansbold.ttf', 18)
pg.display.set_caption('button test')
click_me_button_enabled = False
running = True
class_instances = []
instances = []
instance_count = 0
can_click = True

class Print:
    def __init__(self, text):
        self.text = text
        self.print_stuff(text)

    def print_stuff(self, text):
        print(text)

class Button:
    def __init__(self, x_pos, y_pos, width, height, text, enabled, color, clicked_color):
        self.text = text
        self.x_pos = x_pos
        self.y_pos = y_pos
        self.width = width
        self.height = height
        self.enabled = enabled
        self.color = color
        self.clicked_color = clicked_color
        self.DrawButton()
        self.Clicked()

    def DrawButton(self):
        button_text = font.render(self.text, True, (0, 0, 0))
        button_rect = pg.rect.Rect((self.x_pos, self.y_pos), (self.width, self.height))
        if self.enabled:

            if self.Clicked():
                pg.draw.rect(scr, self.clicked_color, button_rect, 0, 5)
            else:
                pg.draw.rect(scr, self.color, button_rect, 0, 5)
        else:
            pg.draw.rect(scr, (0, 0, 0), button_rect, 0, 5)
        pg.draw.rect(scr, (0, 0, 0), button_rect, 2, 5)
        scr.blit(button_text, (self.x_pos + 4, self.y_pos + 2))

    def Clicked(self):
        mouse_pos = pg.mouse.get_pos()
        left_click = pg.mouse.get_pressed()[0]
        button_rect = pg.rect.Rect((self.x_pos, self.y_pos), (self.width, self.height))
        if left_click and button_rect.collidepoint(mouse_pos) and self.enabled:
            return True
        else:
            return False

while running:
    scr.fill((255,255,255))
    clock.tick(fps)
    my_button_disable = Button(400, 200, 100, 23, "disable", True, (150, 150, 150), (200, 200, 200))
    my_button = Button(400, 300, 100, 23, "click me!", click_me_button_enabled, (150, 150, 150), (200, 200, 200))
    my_button_enable = Button(400, 400, 100, 23, "enable", True, (150, 150, 150), (200, 200, 200))
    my_button_class_gen = Button(100, 300, 150, 23, "generate class", True, (150, 150, 150), (200, 200, 200))

    if my_button_disable.Clicked():
        click_me_button_enabled = False

    if my_button_enable.Clicked():
        click_me_button_enabled = True

    for event in pg.event.get():
        if event.type == pg.QUIT:
            running = False

    if click_me_button_enabled and my_button.Clicked():
        well_done_text = font.render("Well done!", True, (0, 0, 0))
        scr.blit(well_done_text, (300, 300))

    if my_button_class_gen.Clicked() and can_click:
        class_instances.append(Print("class generating..."))
        instance_count += 1
        instances.append(instance_count)
        print(instances)
        print(f"({instance_count})")

    if my_button_class_gen.Clicked():
        can_click = False
    else:
        can_click = True

    pg.display.flip()

pg.quit()



