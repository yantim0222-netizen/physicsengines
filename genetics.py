import math

import pygame
import random
import statistics

def get_filled_semicircle(radius, color, orientation):
    """Creates a transparent surface containing a filled semicircle.

    orientations: 'top', 'bottom', 'left', 'right'
    """
    # 1. Create a surface large enough for a full circle
    diameter = radius * 2
    circle_surf = pygame.Surface((diameter, diameter), pygame.SRCALPHA)

    # 2. Draw a full filled circle on it
    pygame.draw.circle(circle_surf, color, (radius, radius), radius)

    # 3. Slice the surface in half using a Subsurface Rect
    if orientation == "top":
        # Keep the top half (y from 0 to radius)
        return circle_surf.subsurface(pygame.Rect(0, 0, diameter, radius))
    elif orientation == "bottom":
        # Keep the bottom half (y from radius to diameter)
        return circle_surf.subsurface(pygame.Rect(0, radius, diameter, radius))
    elif orientation == "left":
        # Keep the left half (x from 0 to radius)
        return circle_surf.subsurface(pygame.Rect(0, 0, radius, diameter))
    elif orientation == "right":
        # Keep the right half (x from radius to diameter)
        return circle_surf.subsurface(pygame.Rect(radius, 0, radius, diameter))

def get_semicircle_color(gene):
    color = (0, 0, 0)
    match gene[1]:
        case "normal":
            color = (200, 200, 200)#light gray
        case "fast":
            color = (0, 0, 255)#blue
        case "slow":
            color = (255, 0, 0)#red
        case "attractive":
            color = (255, 0, 255)#magenta
        case "unattractive":
            color = (165, 42, 42)#brown
        case "healthy":
            color = (0, 255, 0)#green
        case "weak":
            color = (0, 255, 255)#cyan
    if gene[0] == "dominant":
        return color
    else:
        color = list(color)             #lightens everything if recessive
        for value in range(len(color)):
            if color[value] > 235:
                pass
            else:
                color[value] += 20
        color = tuple(color)
        return color



#gene = ["dominant/recessive", "normal/fast/slow/attractive/unattractive/healthy/weak"]
class Life:
    def __init__(self, gender, gene1, gene2, x, y):
        self.gender = gender
        self.gene1 = gene1
        self.gene2 = gene2
        self.pos = pygame.math.Vector2(x, y)
        self.triangle_centre = pygame.math.Vector2(x+10, y+10)
        self.speed = 2
        self.mate_chance = 25
        self.max_age = 60
        self.age = 0
        self.direction = pygame.math.Vector2(1, 0)
        self.SHIP_LENGTH = 20
        self.SHIP_WIDTH = 20
        self.dir_norm = None
        self.perp_norm = None
        self.nose = None
        self.left_wing = None
        self.right_wing = None
        self.pivot = self.pos
        self.pivot_point = self.pos

    def gene_reader(self):
        if self.gene1[0] == "dominant":
            match self.gene1[1]:
                case "normal":
                    pass
                case "fast":
                    self.speed = 3
                case "slow":
                    self.speed = 1
                case "attractive":
                    self.mate_chance = 45
                case "unattractive":
                    self.mate_chance = 15
                case "healthy":
                    self.max_age = 80
                case "weak":
                    self.max_age = 40
        if self.gene2[0] == "dominant":
            match self.gene2[1]:
                case "normal":
                    pass
                case "fast":
                    if self.gene1[0] == "dominant" and self.gene1[1] == "slow":
                        self.speed = statistics.mean([self.speed, 7])
                    else:
                        self.speed = 3
                case "slow":
                    if self.gene1[0] == "dominant" and self.gene1[1] == "fast":
                        self.speed = statistics.mean([self.speed, 3])
                    else:
                        self.speed = 1
                case "attractive":
                    if self.gene1[0] == "dominant" and self.gene1[1] == "unattractive":
                        self.mate_chance = statistics.mean([self.mate_chance, 45])
                    else:
                        self.mate_chance = 45
                case "unattractive":
                    if self.gene1[0] == "dominant" and self.gene1[1] == "attractive":
                        self.mate_chance = statistics.mean([self.mate_chance, 15])
                    else:
                        self.mate_chance = 15
                case "healthy":
                    if self.gene1[0] == "dominant" and self.gene1[1] == "weak":
                        self.max_age = statistics.mean([self.age, 80])
                    else:
                        self.max_age = 80
                case "weak":
                    if self.gene1[0] == "dominant" and self.gene1[1] == "healthy":
                        self.max_age = statistics.mean([self.age, 40])
                    else:
                        self.max_age = 40
        if self.gene1[0] == "recessive" and self.gene2[0] == "recessive":
            if self.gene1[1] == self.gene2[1]:
                match self.gene1[1]:
                    case "normal":
                        pass
                    case "fast":
                        self.speed = 3
                    case "slow":
                        self.speed = 1
                    case "attractive":
                        self.mate_chance = 45
                    case "unattractive":
                        self.mate_chance = 15
                    case "healthy":
                        self.max_age = 80
                    case "weak":
                        self.max_age = 40



    def move(self):
        choices = ["walk", "sprint", "walk", "sprint", "walk", "sprint", "turn_left", "turn_right"]
        choice = random.choice(choices)
        match choice:
            case "walk":
                self.pos += self.direction * (self.speed / 30)
                self.triangle_centre += self.direction * (self.speed / 30)
            case "sprint":
                self.pos += self.direction * ((self.speed / 30) * 1.5)
                self.triangle_centre += self.direction * ((self.speed / 30) * 1.5)
            case "turn_left":
                self.direction = self.direction.rotate(-1)
            case "turn_right":
                self.direction = self.direction.rotate(1)

    def check_edges(self):
        self.pos.x %= 800
        self.pos.y %= 600
        self.triangle_centre.x %= 800
        self.triangle_centre.y %= 600

    def draw(self):
        if self.direction.length() > 0:
            self.dir_norm = self.direction.normalize()
        else:
            self.dir_norm = pygame.math.Vector2(1, 0)

        self.perp_norm = pygame.math.Vector2(self.dir_norm.y, -self.dir_norm.x)

        # 1. Your pivot is at the tail
        self.pivot_point = self.triangle_centre  # or wherever your tail is located

        # 2. Nose is pushed forward from the tail by the full ship length
        self.nose = self.pivot_point + (self.dir_norm * self.SHIP_LENGTH)

        # 3. BOTH wings are placed at the same spot backward from the nose
        # (e.g., at the tail or partway up), then pushed out symmetrically.
        # Here, they are placed right back at the tail pivot point:
        self.left_wing = self.pivot_point + (self.perp_norm * (self.SHIP_WIDTH / 2))
        self.right_wing = self.pivot_point - (self.perp_norm * (self.SHIP_WIDTH / 2))
        if self.gender == "male":
            pygame.draw.polygon(screen, (0, 0, 255), [self.nose, self.left_wing, self.right_wing])
        else:
            pygame.draw.polygon(screen, (255, 0, 255), [self.nose, self.left_wing, self.right_wing])
        gene1_color = get_semicircle_color(self.gene1)
        gene2_color = get_semicircle_color(self.gene2)
        left_semicircle = get_filled_semicircle(10, gene1_color, "left")
        right_semicircle = get_filled_semicircle(10, gene2_color, "right")
        screen.blit(left_semicircle, (self.pos.x, self.pos.y))
        screen.blit(right_semicircle, (self.pos.x + 10, self.pos.y))

    def able_to_reproduce(self, life_2):
        distance = math.sqrt((self.pos.x - life_2.pos.x)**2 + (self.pos.y - life_2.pos.y)**2)
        if self.age >= 16 and life_2.age >= 16:
            if self.gender == "male":
                if distance <= 30 and life_2.gender == "female":
                    return True
                else:
                    return False
            else:
                if distance <= 30 and life_2.gender == "male":
                    return True
                else:
                    return False
        else:
            return False

    def update(self):
        self.age += 1


if __name__ == '__main__':
    pygame.init()
    screen = pygame.display.set_mode((800, 600))
    timer = 0
    timer2 = 0
    lives = []
    for _ in range(40):
        gender = random.choice(["male", "female"])
        gene1 = [random.choice(["dominant", "recessive"]), random.choice(["normal", "fast", "slow", "attractive", "unattractive", "healthy", "healthy", "weak"])]
        gene2 = [random.choice(["dominant", "recessive"]),random.choice(["normal", "fast", "slow", "attractive", "unattractive", "healthy", "healthy", "weak"])]
        pos_x = random.randint(1, 800)
        pos_y = random.randint(1, 600)
        starter_life = Life(gender, gene1, gene2, pos_x, pos_y)
        lives.append(starter_life)
    can_birth = True
    running = True
    while running:
        for life in lives:
            life.move()
            life.check_edges()
        if can_birth:
            for index in range(len(lives)-1):
                if lives[index].able_to_reproduce(lives[index+1]):
                    gender = random.choice(["male", "female"])
                    gene1 = random.choice([lives[index].gene1, lives[index+1].gene1])
                    gene2 = random.choice([lives[index].gene2, lives[index+1].gene2])
                    if lives[index].gender == "female":
                        new_life = Life(gender, gene1, gene2, lives[index].pos.x, lives[index].pos.y)
                    else:
                        new_life = Life(gender, gene1, gene2, lives[index+1].pos.x, lives[index+1].pos.y)
                    if random.randint(1, 2) == 2:
                        gender = random.choice(["male", "female"])
                        gene1 = random.choice([lives[index].gene1, lives[index + 1].gene1])
                        gene2 = random.choice([lives[index].gene2, lives[index + 1].gene2])
                        if lives[index].gender == "female":
                            new_life2 = Life(gender, gene1, gene2, lives[index].pos.x, lives[index].pos.y)
                        else:
                            new_life2 = Life(gender, gene1, gene2, lives[index + 1].pos.x, lives[index + 1].pos.y)
                        lives.append(new_life2)
                    lives.append(new_life)
                    can_birth = False
            print(len(lives))

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
        screen.fill((255, 255, 255))
        current_time = pygame.time.get_ticks()
        if current_time >= timer:
            #print("1 second passed!")
            timer = current_time + 1000 #put update method here
            for life in lives:
                life.update()
                if life.age >= life.max_age:
                    lives.remove(life)
        if current_time >= timer2:
            timer2 = current_time + 2000
            can_birth = True
        for life in lives:
            life.draw()
        #print(can_birth)
        pygame.display.flip()
pygame.quit()