import pygame as pg
import pygame_textinput
import math

#from rotation import event   ????

pg.init()

def quit_game():
    pg.quit()

def screen():
    return pg.display.set_mode((1250, 750))

def font():
    return pg.font.Font('freesansbold.ttf', 18)

#def quit_detect():
#    for i in pg.event.get():
#        if i.type == pg.QUIT:
#            return True
#    return False

def handle_quit(events):
    return any(event.type == pg.QUIT for event in events)

def draw_screen(screen, colour):
    screen.fill(colour)

def side_bar_draw(screen):
    pg.draw.rect(screen, (0, 0, 175), pg.Rect(0, 0, 250, 750))

def upd_screen():
    pg.display.flip()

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

def dot_product(v1, v2):
    return v1[0] * v2[0] + v1[1] * v2[1]


def get_axes(vertices):
    """Generates normalized perpendicular normals (axes) for all edges of a polygon."""
    axes = []
    n = len(vertices)
    for i in range(n):
        p1 = vertices[i]
        p2 = vertices[(i + 1) % n]  # Wrap around to the first vertex

        # Edge vector
        edge = (p2[0] - p1[0], p2[1] - p1[1])

        # Normal vector (perpendicular to edge)
        normal = (-edge[1], edge[0])

        # Normalize the vector
        length = math.hypot(normal[0], normal[1])
        if length != 0:
            axes.append((normal[0] / length, normal[1] / length))

    return axes

def project_polygon(axis, vertices):
    """Projects all vertices onto an axis and returns the min and max scalar values."""
    min_val = dot_product(axis, vertices[0])
    max_val = min_val
    for v in vertices[1:]:
        val = dot_product(axis, v)
        if val < min_val:
            min_val = val
        elif val > max_val:
            max_val = val
    return min_val, max_val


def check_sat_collision(poly_a, poly_b):
    def get_polygon_center(vertices):
        sum_x = sum(v[0] for v in vertices)
        sum_y = sum(v[1] for v in vertices)
        n = len(vertices)
        return (sum_x / n, sum_y / n)
    """
    Checks if poly_a and poly_b intersect using SAT.
    Returns: (is_colliding, overlap_depth, collision_axis)
    """
    axes = get_axes(poly_a) + get_axes(poly_b)

    min_overlap = float('inf')
    smallest_axis = None

    for axis in axes:
        # Project both polygons onto the current axis
        min_a, max_a = project_polygon(axis, poly_a)
        min_b, max_b = project_polygon(axis, poly_b)

        # Check if projections overlap: max1 >= min2 and max2 >= min1
        if not (max_a >= min_b and max_b >= min_a):
            # Found a separating axis! No collision at all.
            return False, 0, None

        # Calculate overlap depth on this axis
        overlap = min(max_a, max_b) - max(min_a, min_b)

        # Track the smallest overlap (this will be our push-out vector)
        if overlap < min_overlap:
            min_overlap = overlap
            smallest_axis = axis



    return True, min_overlap, smallest_axis

class Text:
    def __init__(self, pos_x, pos_y, font, text):
        self.pos_x = pos_x
        self.pos_y = pos_y
        self.font = font
        self.text = text

    def draw_text(self):
        text = self.font.render(self.text, True, (0, 0, 0))
        scr.blit(text, (self.pos_x, self.pos_y))




class Button:
    def __init__(self, x_pos, y_pos, width, height, font, text, enabled, color, clicked_color):
        self.text = text
        self.font = font
        self.x_pos = x_pos
        self.y_pos = y_pos
        self.width = width
        self.height = height
        self.enabled = enabled
        self.color = color
        self.clicked_color = clicked_color
        self.draw_button()
        self.clicked()
        self.rect = pg.Rect((self.x_pos, self.y_pos), (self.width, self.height))

    def draw_button(self):
        button_text = self.font.render(self.text, True, (0, 0, 0))
        button_rect = pg.rect.Rect((self.x_pos, self.y_pos), (self.width, self.height))
        if self.enabled:

            if self.clicked():
                pg.draw.rect(scr, self.clicked_color, button_rect, 0, 5)
            else:
                pg.draw.rect(scr, self.color, button_rect, 0, 5)
        else:
            pg.draw.rect(scr, (0, 0, 0), button_rect, 0, 5)
        pg.draw.rect(scr, (0, 0, 0), button_rect, 2, 5)
        scr.blit(button_text, (self.x_pos + 4, self.y_pos + 2))

    def clicked(self):
        mouse_pos = pg.mouse.get_pos()
        left_click = pg.mouse.get_pressed()[0]
        button_rect = pg.rect.Rect((self.x_pos, self.y_pos), (self.width, self.height))
        if left_click and button_rect.collidepoint(mouse_pos) and self.enabled:
            return True
        else:
            return False

class Dropdown:
    def __init__(self, x, y, width, options, font, option_height=30, color=(150, 150, 150), hover_color=(180,180,180), text_color=(0,0,0)):
        self.x = x
        self.y = y
        self.width = width
        self.options = options
        self.font = font
        self.option_height = option_height
        self.color = color
        self.hover_color = hover_color
        self.text_color = text_color

        self.selected = options[0]
        self.open = False
        self.rect = pg.Rect(x, y, width, option_height)

    def update(self, events):
        mouse_pos = pg.mouse.get_pos()
        for event in events:
            if event.type == pg.MOUSEBUTTONDOWN:
                # Toggle dropdown if main box clicked
                if self.rect.collidepoint(mouse_pos):
                    self.open = not self.open
                elif self.open:
                    # Check clicks on options
                    for i, option in enumerate(self.options):
                        opt_rect = pg.Rect(self.x, self.y + (i+1)*self.option_height, self.width, self.option_height)
                        if opt_rect.collidepoint(mouse_pos):
                            self.selected = option
                            self.open = False
                            break
                    else:
                        # Click outside closes dropdown
                        self.open = False

    def draw(self, screen):
        # Draw main box
        pg.draw.rect(screen, self.color, self.rect, 0, 5)
        pg.draw.rect(screen, (0, 0, 0), self.rect, 2, 5)
        screen.blit(self.font.render(self.selected, True, self.text_color), (self.x+5, self.y+5))

        # Draw options if open
        if self.open:
            for i, option in enumerate(self.options):
                opt_rect = pg.Rect(self.x, self.y + (i+1)*self.option_height, self.width, self.option_height)
                # Highlight if hovered
                if opt_rect.collidepoint(pg.mouse.get_pos()):
                    pg.draw.rect(screen, self.hover_color, opt_rect)
                    pg.draw.rect(screen, (0, 0, 0), opt_rect, 2, 0)
                else:
                    pg.draw.rect(screen, self.color, opt_rect)
                    pg.draw.rect(screen, (0, 0, 0), opt_rect, 2, 0)
                screen.blit(self.font.render(option, True, self.text_color), (opt_rect.x+5, opt_rect.y+5))


class TextInput:
    def __init__(self, pos_x, pos_y, max_txt_len=4, scr_x_bound=False, scr_y_bound=False, width=40):
        self.pos_x = pos_x
        self.pos_y = pos_y
        self.max_txt_len = max_txt_len
        self.scr_x_bound = scr_x_bound
        self.scr_y_bound = scr_y_bound

        # PROTECTION: Force it to save your custom width parameter permanently
        self.width = width
        self.height = 30
        self.padding = 8
        self.active = False

        self.text_manager = pygame_textinput.TextInputManager(
            validator=lambda x: (x.isnumeric() or x == "") and len(x) <= self.max_txt_len
        )
        self.text_box = pygame_textinput.TextInputVisualizer(self.text_manager)

    def update_box(self, events):
        mouse_pos = pg.mouse.get_pos()
        left_click = pg.mouse.get_pressed()[0]

        # Uses self.width dynamically
        rect = pg.Rect(self.pos_x, self.pos_y, self.width, self.height)

        if left_click and rect.collidepoint(mouse_pos):
            self.active = True
        elif left_click and not rect.collidepoint(mouse_pos):
            self.active = False

        if not self.active:
            return

        # Handle text updating boundaries securely
        if self.scr_x_bound:
            text_val = self.text_manager.value
            text_manager_int = 0 if text_val == "" else int(text_val)
            if text_manager_int <= 1250 or text_val == "":
                self.text_box.update(events)
            else:
                self.text_manager.value = ""
        elif self.scr_y_bound:
            text_val = self.text_manager.value
            if text_val == "" or int(text_val) <= 750:
                self.text_box.update(events)
            else:
                self.text_manager.value = ""
        else:
            self.text_box.update(events)

    def draw_box(self, screen):
        # Clears box interior
        pg.draw.rect(screen, (255, 255, 255), pg.Rect(self.pos_x, self.pos_y, self.width, self.height), 0, 5)

        # Border changes color depending on active status
        border_color = (0, 0, 0) if self.active else (220, 220, 220)
        pg.draw.rect(screen, border_color, pg.Rect(self.pos_x, self.pos_y, self.width, self.height), 2, 5)

        # Blit text surface
        screen.blit(self.text_box.surface, (self.pos_x + 6, self.pos_y + 4))

class Polygon:
    def __init__(self, vertices, radius, dt, gravity, velocity=(0, 0), angular_velocity=0.0):
        self.vertices = vertices
        self.radius = radius
        self.velocity = list(velocity)  # [vx, vy]
        self.angular_velocity = angular_velocity
        self.dt = dt
        self.gravity = gravity
        self.center = self.get_center()

        self.inv_mass = 1.0
        self.inv_inertia = 2.0 / (radius ** 2)

    def get_center(self):
        sum_x = sum(v[0] for v in self.vertices)
        sum_y = sum(v[1] for v in self.vertices)
        n = len(self.vertices)
        return (sum_x / n, sum_y / n)

    def update(self, gravity=980):  # Real pixel gravity is much higher when using seconds-based dt!
        # 1. Apply gravity using dt (acceleration * time)
        self.velocity[1] += gravity * self.dt

        # 2. Apply linear movement to vertices using dt (velocity * time)
        for i in range(len(self.vertices)):
            self.vertices[i] = (
                self.vertices[i][0] + self.velocity[0] * self.dt,
                self.vertices[i][1] + self.velocity[1] * self.dt
            )

        # FIX: Don't forget dt on the center update!
        self.center = (
            self.center[0] + self.velocity[0] * self.dt,
            self.center[1] + self.velocity[1] * self.dt
        )

        # 3. Apply rotation scaled by dt
        if self.angular_velocity != 0:
            dtheta = self.angular_velocity * self.dt
            cos_theta = math.cos(dtheta)
            sin_theta = math.sin(dtheta)
            new_vertices = []

            for v in self.vertices:
                rx = v[0] - self.center[0]
                ry = v[1] - self.center[1]

                rot_x = rx * cos_theta - ry * sin_theta
                rot_y = rx * sin_theta + ry * cos_theta

                new_vertices.append((rot_x + self.center[0], rot_y + self.center[1]))

            self.vertices = new_vertices



    def draw(self, surface, color=(220, 220, 220), outline_color=(0, 0, 0), outline_width=2):
        # Convert float vertices to integers for Pygame rendering
        draw_vertices = [(int(v[0]), int(v[1])) for v in self.vertices]

        # Draw the filled polygon body
        pg.draw.polygon(surface, color, draw_vertices)

        # Draw the outline border
        if outline_width > 0:
            pg.draw.polygon(surface, outline_color, draw_vertices, width=outline_width)

    def find_contact_point(self, normal, overlap):
        furthest_vertex = self.vertices[0]
        min_dot = normal[0] * furthest_vertex[0] + normal[1] * furthest_vertex[1]

        for v in self.vertices[1:]:
            dot = normal[0] * v[0] + normal[1] * v[1]
            if dot < min_dot:
                min_dot = dot
                furthest_vertex = v
        return furthest_vertex

    def resolve_static_collision(self, normal, overlap, restitution=0.5):
        for i in range(len(self.vertices)):
            self.vertices[i] = (
                self.vertices[i][0] + normal[0] * overlap,
                self.vertices[i][1] + normal[1] * overlap
            )
        self.center = self.get_center()

        contact = self.find_contact_point(normal, overlap)
        r = (contact[0] - self.center[0], contact[1] - self.center[1])

        angular_linear_vx = -self.angular_velocity * r[1]
        angular_linear_vy = self.angular_velocity * r[0]

        v_contact_x = self.velocity[0] + angular_linear_vx
        v_contact_y = self.velocity[1] + angular_linear_vy

        v_dot_n = v_contact_x * normal[0] + v_contact_y * normal[1]
        if v_dot_n > 0:
            return

        r_cross_n = (r[0] * normal[1]) - (r[1] * normal[0])
        numerator = -(1.0 + restitution) * v_dot_n
        denominator = self.inv_mass + (r_cross_n ** 2 * self.inv_inertia)

        if denominator == 0:
            return
        j = numerator / denominator

        self.velocity[0] += j * self.inv_mass * normal[0]
        self.velocity[1] += j * self.inv_mass * normal[1]
        self.angular_velocity += j * r_cross_n * self.inv_inertia






class Circle:
    def __init__(self, dt, gravity, radius=10, pos_x=260, pos_y=10, x_speed=400, y_speed=0):
        self.radius = radius
        self.pos_x = pos_x
        self.pos_y = pos_y

        # TIP: Standardise speeds to pixels-per-second. If x_speed is 10,
        # it only moves 10 pixels a second, which looks like rolling.
        # Setting it to 400 makes it visibly fly!
        self.x_speed = x_speed
        self.y_speed = y_speed

        self.dt = dt
        self.gravity = gravity
        self.is_grounded = False

    def calculate(self):
        # 1. Apply gravity only if completely airborne
        if not self.is_grounded:
            self.y_speed += self.gravity * self.dt

        # 2. Update movement positions
        self.pos_x += self.x_speed * self.dt
        self.pos_y += self.y_speed * self.dt

        # --- BOUNDARY PHYSICS ---

        # Left wall
        if self.pos_x <= 250 + self.radius:
            self.pos_x = 250 + self.radius
            self.x_speed = -self.x_speed * 0.75

        # Right wall
        if self.pos_x >= 1250 - self.radius:
            self.pos_x = 1250 - self.radius
            self.x_speed = -self.x_speed * 0.75

        # Ceiling
        if self.pos_y <= self.radius:
            self.pos_y = self.radius
            self.y_speed = -self.y_speed * 0.75

        # Ground (Only calculate if NOT already resting)
        if not self.is_grounded and self.pos_y >= 750 - self.radius:
            self.pos_y = 750 - self.radius

            # If it's hitting hard enough, bounce!
            if abs(self.y_speed) > 20:
                self.y_speed = -self.y_speed * 0.55  # Clean dampening inversion
                self.x_speed = self.x_speed * 0.85  # Roll friction
            else:
                # Completely settle the ball once it loses energy
                self.y_speed = 0
                self.is_grounded = True

        # Apply gentle friction over time while rolling on the ground
        if self.is_grounded:
            self.x_speed = self.x_speed * 0.95

        # Clean cutoff to prevent tiny float rounding movements (shaking prevention)
        if abs(self.x_speed) < 2:
            self.x_speed = 0


    def draw(self, scr):
        pg.draw.circle(scr, (0, 0, 0), (int(self.pos_x), int(self.pos_y)), self.radius, 2)




def circle_on_circle_collisions(circle_instances):
    for circle in circle_instances:
        circle.dt = dt
        circle.calculate()
        # --- UPDATED CIRCLE-ON-CIRCLE COLLISION CODE ---

        # 2. Compare only the generated circles list against itself
    for i in range(len(circle_instances)):
        for j in range(i + 1, len(circle_instances)):
            c1 = circle_instances[i]
            c2 = circle_instances[j]

            # Distance calculations between circle centers
            dx = c2.pos_x - c1.pos_x
            dy = c2.pos_y - c1.pos_y
            distance = (dx ** 2 + dy ** 2) ** 0.5
            min_distance = c1.radius + c2.radius

            # Check if they are overlapping
            if distance < min_distance:
                # Avoid dividing by zero if they are perfectly overlapping
                if distance == 0:
                    distance = 0.1
                    dx = 0.1

                # Calculate normal direction vectors
                nx = dx / distance
                ny = dy / distance

                # A. POSITIONAL CORRECTION: Push them apart so they don't stick
                overlap = min_distance - distance
                c1.pos_x -= nx * overlap * 0.5
                c1.pos_y -= ny * overlap * 0.5
                c2.pos_x += nx * overlap * 0.5
                c2.pos_y += ny * overlap * 0.5

                # B. IMPULSE PHYSICS: Relative velocity along the normal vector
                kx = c1.x_speed - c2.x_speed
                ky = c1.y_speed - c2.y_speed

                # If they are already moving away from each other, ignore
                if (nx * kx + ny * ky) > 0:
                    p = 2 * (nx * kx + ny * ky) / 2  # Equal mass assumption

                    # Apply velocity changes (bounciness factor = 0.75)
                    c1.x_speed -= p * nx * 0.75
                    c1.y_speed -= p * ny * 0.75
                    c2.x_speed += p * nx * 0.75
                    c2.y_speed += p * ny * 0.75

                    # Wake up both circles if they were asleep/grounded on the floor
                    c1.is_grounded = False
                    c2.is_grounded = False



if __name__ == "__main__":
    paused = False
    frame_rate = 100
    clock = pg.time.Clock()
    clock.tick(frame_rate)
    dt = clock.tick(60)/frame_rate
    #active_text_box = None
    gravity = 1000
    #frame_gravity  = gravity / frame_rate
    running = True
    scr_color = (255, 255, 255)
    scr = screen()
    can_click_circle_gen = True
    #circle_1 = Circle(dt, gravity)
    if frame_rate > 99:
        frame_rate_text = Text(1195-(frame_rate - 80), 0, font(), str(frame_rate) + "fps")
    else:
        frame_rate_text = Text(1195, 0, font(), str(frame_rate) + "fps")
    pause_button = Button(65, 0, 65, 25, font(), "pause", True, (150, 150, 150), (200, 200, 200))
    circle_gen = Button(0, 30, 125, 25, font(), "spawn circle", True, (150, 150, 150), (200, 200, 200))
    circle_gen_radius_input = TextInput(70, 55, 2)
    circle_radius_txt = Text(0, 60, font(), " radius:")
    circle_x_txt = Text(110, 60, font(), " x:")
    circle_x_input = TextInput(140, 55, 4, True, False, 100)
    circle_y_txt = Text(0, 90, font(), " y:")
    circle_y_input = TextInput(30, 90, 4, False, True, 100)
    polygon_gen = Button(0, 120, 140, 25, font(), "spawn polygon", True, (150, 150, 150), (200, 200, 200))
    polygon_gen_dropdown_txt = Text(0, 155, font(), " sides:")
    polygon_gen_sides = Dropdown(130, 150, 85, ["3 sides", "4 sides", "5 sides", "6 sides", "7 sides", "8 sides", "9 sides", "10 sides", "11 sides", "12 sides"], font())
    polygon_gen_radius_txt = Text(0, 185, font(), " radius:")
    polygon_gen_radius_input = TextInput(70, 180, 2)
    polygon_gen_x_txt = Text(110, 180, font(), " x:")
    polygon_gen_x_input = TextInput(135, 180, 4, True, False, 100)
    polygon_gen_y_txt = Text(0, 215, font(), " y:")
    polygon_gen_y_input = TextInput(25, 215, 4, False, True, 100)
    spring_button = Button(0, 255, 130, 25 ,font(), "spawn spring", True, (150, 150, 150), (200, 200, 200))
    spring_pos1_xa = Text(0, 290, font(), " x1:")
    spring_gen_xa_input = TextInput(35, 285, 4, True, False, 100)
    circle_instances = []
    polygon_instances = []
    sides = 4
    SUB_STEPS = 5
    print("paused:", paused)
    #print("Text input properties:", vars(circle_gen_radius_input))

    while running:
        raw_dt = clock.tick(60) / 1000.0
        if raw_dt > 0.1:
            raw_dt = 0.1
        sub_dt = raw_dt / SUB_STEPS
        # ==========================================
        # STEP 1: INPUTS & EVENTS
        # ==========================================
        # 1. Capture the events once per frame for your inputs/dropdowns
        events = pg.event.get()

        # 2. Check the event list for window actions and button clicks
        for event in events:
            if event.type == pg.QUIT:
                running = False

            elif event.type == pg.MOUSEBUTTONDOWN:
                if event.button == 1:  # Left click

                    # Check your button clicks here using their rectangles!
                    if circle_gen.rect.collidepoint(event.pos):
                        # Spawn the circle and pull the custom radius from your input box text!
                        # (Assuming circle_gen_radius_input.text holds a number string like "15")
                        try:
                            circle_r = int(circle_gen_radius_input.text_box.value)
                        except ValueError:
                            circle_r = 10  # Default fallback if box is empty or invalid

                        try:
                            # Fetch the string from your circle_x_input text box
                            chosen_x = int(circle_x_input.text_manager.value)
                        except ValueError:
                            # Fallback default X position if the text box is empty
                            chosen_x = 0

                        try:
                            # Fetch the string from your circle_x_input text box
                            chosen_y = int(circle_y_input.text_manager.value)
                        except ValueError:
                            # Fallback default y position if the text box is empty
                            chosen_y = 0

                        circle_instance = Circle(dt, gravity, pos_x=chosen_x+250, pos_y=chosen_y, radius=circle_r, x_speed=0, y_speed=0)
                        circle_instances.append(circle_instance)

                    elif pause_button.rect.collidepoint(event.pos):
                        # Handle pause logic here
                        if not paused:
                            paused = True
                        elif paused:
                            paused = False
                        print("paused:", paused)

                    elif polygon_gen.rect.collidepoint(event.pos):
                        # Handle polygon generation here



                        if polygon_gen_sides.selected == "3 sides":
                            sides = 3
                        elif polygon_gen_sides.selected == "4 sides":
                            sides = 4
                        elif polygon_gen_sides.selected == "5 sides":
                            sides = 5
                        elif polygon_gen_sides.selected == "6 sides":
                            sides = 6
                        elif polygon_gen_sides.selected == "7 sides":
                            sides = 7
                        elif polygon_gen_sides.selected == "8 sides":
                            sides = 8
                        elif polygon_gen_sides.selected == "9 sides":
                            sides = 9
                        elif polygon_gen_sides.selected == "10 sides":
                            sides = 10
                        elif polygon_gen_sides.selected == "11 sides":
                            sides = 11
                        elif polygon_gen_sides.selected == "12 sides":
                            sides = 12


                        try:
                            # Fetch the string from your circle_x_input text box
                            poly_chosen_x = int(polygon_gen_x_input.text_manager.value)
                        except ValueError:
                            poly_chosen_x = 750

                        try:
                            # Fetch the string from your circle_x_input text box
                            poly_chosen_y = int(polygon_gen_y_input.text_manager.value)
                        except ValueError:
                            poly_chosen_y = 0

                        try:
                            # Fetch the string from your circle_x_input text box
                            poly_chosen_radius = int(polygon_gen_radius_input.text_manager.value)
                        except ValueError:
                            poly_chosen_radius = 50

                        vertices = polygon_point_generator((poly_chosen_x+250, poly_chosen_y), poly_chosen_radius, sides)

                        polygon_instance = Polygon(vertices, 50, dt, gravity)
                        polygon_instances.append(polygon_instance)

                    elif spring_button.rect.collidepoint(event.pos):
                        # Handle spring logic here
                        pass

        # 3. Update UI UI Inputs that require the entire frame's event list
        circle_x_input.update_box(events)
        circle_y_input.update_box(events)
        circle_gen_radius_input.update_box(events)
        polygon_gen_sides.update(events)
        polygon_gen_radius_input.update_box(events)
        polygon_gen_x_input.update_box(events)
        polygon_gen_y_input.update_box(events)
        spring_gen_xa_input.update_box(events)

        # ==========================================
        # STEP 2: PHYSICS & CALCULATIONS
        # ==========================================
        #circle_1.dt = dt
        #circle_1.calculate()
        if not paused:
            circle_on_circle_collisions(circle_instances)

            for _ in range(SUB_STEPS):
                for poly in polygon_instances:
                    # Pass the tiny sub_dt to the polygon
                    poly.dt = sub_dt
                    poly.update(gravity=980)

                    # Check collision during every mini-step
                    static_box = [(250, 750), (1250, 750), (250, 800), (1250, 800)]
                    is_colliding, overlap, axis = check_sat_collision(poly.vertices, static_box)

                    if is_colliding:
                        print(f"COLLISION! Overlap: {overlap}, Normal: {axis}, Center before fix: {poly.center}")
                        center_static = (750, 775)
                        direction = (poly.center[0] - center_static[0], poly.center[1] - center_static[1])

                        if (axis[0] * direction[0] + axis[1] * direction[1]) < 0:
                            axis = (-axis[0], -axis[1])

                        poly.resolve_static_collision(axis, overlap, restitution=0.5)
                        print(f"Center AFTER fix: {poly.center}, Velocity: {poly.velocity}")

            # for poly in polygon_instances:
            #     # 1. Update movement and rotation directly on the object
            #     poly.update(gravity=900)
            #     print(f"Poly Center: {poly.center}, Velocity: {poly.velocity}")
            #     # 2. Define static box with correct vertex order
            #     static_box = [(250, 750), (1250, 750), (250, 800), (1250, 800)]
            #
            #     # 3. Check SAT collision
            #     is_colliding, overlap, axis = check_sat_collision(poly.vertices, static_box)
            #
            #     if is_colliding:
            #         # 4. Ensure axis points correctly from the static box to the polygon
            #         center_static = (750, 375)  # Center of the static box
            #         direction = (poly.center[0] - center_static[0], poly.center[1] - center_static[1])
            #
            #         if (axis[0] * direction[0] + axis[1] * direction[1]) < 0:
            #             axis = (-axis[0], -axis[1])
            #
            #         # 5. Resolve collision directly on the object
            #         poly.resolve_static_collision(axis, overlap, restitution=0.5)



        # ==========================================
        # STEP 3: DRAWING & RENDERING (Order matters: Back to Front)
        # ==========================================
        scr.fill((255, 255, 255))  # 1. Background clear

        # 2. Render Physics Objects
        #circle_1.draw(scr)
        for circle in circle_instances:
            circle.draw(scr)

        for polygon in polygon_instances:
            polygon.draw(scr)

        # 3. Render Interface Backgrounds
        side_bar_draw(scr)

        # 4. Render UI Buttons and Inputs
        pause_button.draw_button()
        circle_gen.draw_button()
        polygon_gen.draw_button()
        spring_button.draw_button()

        circle_gen_radius_input.draw_box(scr)
        circle_x_input.draw_box(scr)
        circle_y_input.draw_box(scr)
        polygon_gen_sides.draw(scr)
        polygon_gen_radius_input.draw_box(scr)
        polygon_gen_x_input.draw_box(scr)
        polygon_gen_y_input.draw_box(scr)
        spring_gen_xa_input.draw_box(scr)

        # 5. Render Texts on top of everything else
        frame_rate_text.draw_text()
        circle_radius_txt.draw_text()
        circle_x_txt.draw_text()
        circle_y_txt.draw_text()
        polygon_gen_dropdown_txt.draw_text()
        polygon_gen_radius_txt.draw_text()
        polygon_gen_x_txt.draw_text()
        polygon_gen_y_txt.draw_text()
        spring_pos1_xa.draw_text()

        # 6. Final display push
        pg.display.flip()
        dt = clock.tick(frame_rate) / 1000.0


    # while running:
    #     events = pg.event.get()
    #
    #     for event in pg.event.get():
    #
    #         # Handles closing the window cleanly
    #         if event.type == pg.QUIT:
    #             running = False
    #
    #         # Handles your click exactly once per press
    #         elif event.type == pg.MOUSEBUTTONDOWN:
    #             if event.button == 1:  # Left click
    #
    #                 # Check if mouse clicked inside the generator button's boundaries
    #                 if circle_gen.rect.collidepoint(event.pos):
    #                     # Fire the circle upwards into the air with plenty of speed!
    #                     circle_instance = Circle(dt, gravity, x_speed=400, y_speed=-300)
    #                     circle_instances.append(circle_instance)
    #
    #     # for event in pg.event.get():
    #     #     if event.type == pg.QUIT:
    #     #         run = False
    #     #
    #     #     # FIX: Only trigger the creation ONCE when the mouse goes down
    #     #     if event.type == pg.MOUSEBUTTONDOWN:
    #     #         if event.button == 1:  # Left click
    #     #             # Check if mouse is hovering over the circle generator button bounds
    #     #             if circle_gen.rect.collidepoint(event.pos):
    #     #                 # Instantiate ONE single circle with plenty of initial speed
    #     #                 circle_instance = Circle(dt, gravity, x_speed=400, y_speed=-300)  # Negative y fires it UP
    #     #                circle_instances.append(circle_instance)
    #
    #     # if handle_quit(events):
    #     #     running = False
    #
    #     for circle in circle_instances:
    #         circle.calculate()
    #
    #     #dt = clock.tick(60)
    #
    #     draw_screen(scr, scr_color)  # draw screen
    #
    #     # for box in text_boxes:
    #     #     box.active = True
    #
    #     # for event in events:  # 2. Handle input
    #     #     if event.type == pg.MOUSEBUTTONDOWN:
    #     #         active_text_box = None
    #     #         for box in text_boxes:
    #     #             if box.get_rect().collidepoint(event.pos):
    #     #                 active_text_box = box
    #     #                 break
    #     #         for box in text_boxes:
    #     #             box.active = (box == active_text_box)
    #     #
    #     # for box in text_boxes:  # 3. Update + draw everything
    #     #     box.update_box_with_dt(events, dt)
    #     #     box.draw_box(scr)
    #     #     pg.display.flip()
    #
    #     circle_1.calculate()
    #     circle_1.draw(scr)
    #     frame_rate_text.draw_text()
    #     side_bar_draw(scr)#draws sidebar
    #     pause_button.draw_button()
    #     pause_button.clicked()
    #     circle_gen.draw_button()
    #     circle_gen.clicked()
    #     polygon_gen.draw_button()
    #     polygon_gen.clicked()
    #     circle_radius_txt.draw_text()
    #     circle_radius_x_txt.draw_text()
    #     circle_x_input.update_box(events)
    #     circle_gen_radius_input.draw_box(scr)
    #
    #     polygon_gen_dropdown_txt.draw_text()
    #     polygon_gen_options.draw(scr)
    #     polygon_gen_options.update(events)
    #     polygon_gen_radius_txt.draw_text()
    #     polygon_gen_radius_input.update_box(events)
    #     polygon_gen_radius_input.draw_box(scr)
    #     circle_gen_radius_input.update_box(events)
    #     circle_gen_radius_input.draw_box(scr)
    #     # circle_gen_radius_input = TextInput(0, 40)
    #     spring_button.draw_button()
    #     spring_button.clicked()
    #     spring_pos1_x.draw_text()
    #     spring_gen_xi_input.update_box(events)
    #     spring_gen_xi_input.draw_box(scr)
    #     # if circle_gen.clicked() and can_click_circle_gen:
    #     #     # Give it a high initial horizontal and downward speed (e.g., 400 pixels/sec)
    #     #     circle_instance = Circle(dt, gravity, x_speed=400, y_speed=200)
    #     #     circle_instances.append(circle_instance)
    #     #     can_click_circle_gen = False
    #     # # if circle_gen.clicked() and can_click_circle_gen:
    #     # #     # Creates the circle and appends it to the standard list
    #     # #     circle_instance = Circle(dt, gravity)
    #     # #     circle_instances.append(circle_instance)
    #     # #     can_click_circle_gen = False
    #     #
    #     # if not circle_gen.clicked() and not can_click_circle_gen:
    #     #     can_click_circle_gen = True
    #     #
    #     # # 2. Loop through every single circle to calculate and draw them
    #     # for circle in circle_instances:
    #     #     circle.calculate()
    #     #     circle.draw(scr)
    #     #if circle_gen.clicked() and can_click_circle_gen:
    #     #    circle_instance = Circle(dt, gravity)
    #     #   circle_instances.append(circle_instance)
    #     #   #circle_instances.draw(scr)
    #     #    #circle_instances.calculate()
    #     #    can_click_circle_gen = False
    #     #if not circle_gen.clicked() and not can_click_circle_gen:
    #     #    can_click_circle_gen = True
    #     #run_circles(circle_instances)
    #     #upd_screen()#update screen
    #     pg.display.flip()
    #     dt = clock.tick(60) / 1000.0
    quit_game()#quit
#sim screen = 1250 by 750 : x, y







