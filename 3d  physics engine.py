import math
import sys
import numpy as np
import pygame
import moderngl
from pyrr import Matrix44


def create_grid_vao(ctx, prog, half_size=10.0, step=1.0):
    lines = []
    coords = np.arange(-half_size, half_size + 1e-6, step, dtype="f4")
    for c in coords:
        lines.extend([c, 0.0, -half_size, c, 0.0, half_size])
        lines.extend([-half_size, 0.0, c, half_size, 0.0, c])
    vbo = ctx.buffer(np.array(lines, dtype="f4").tobytes())
    return ctx.vertex_array(prog, [(vbo, "3f", "in_pos")])


pygame.init()
WIDTH, HEIGHT = 1000, 750
pygame.display.set_mode((WIDTH, HEIGHT), pygame.OPENGL | pygame.DOUBLEBUF)
ctx = moderngl.create_context()
ctx.enable(moderngl.DEPTH_TEST)
ctx.enable(moderngl.BLEND)
ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA

prog_3d = ctx.program(
    vertex_shader="""
        #version 330
        in vec3 in_pos;
        uniform mat4 u_mvp;
        void main() {
            gl_Position = u_mvp * vec4(in_pos, 1.0);
        }
    """,
    fragment_shader="""
        #version 330
        uniform vec4 u_color;
        out vec4 fragColor;
        void main() {
            fragColor = u_color;
        }
    """,
)

prog_2d = ctx.program(
    vertex_shader="""
        #version 330
        in vec2 in_pos;
        in vec2 in_uv;
        out vec2 v_uv;
        void main() {
            v_uv = in_uv;
            gl_Position = vec4(in_pos, 0.0, 1.0);
        }
    """,
    fragment_shader="""
        #version 330
        uniform sampler2D u_tex;
        in vec2 v_uv;
        out vec4 fragColor;
        void main() {
            fragColor = texture(u_tex, v_uv);
        }
    """,
)

# Your existing cube `vao` and `edge_vao` go here...

vertices = np.array([
    # Front (+Z)
    -0.5, -0.5,  0.5,   0.5, -0.5,  0.5,   0.5,  0.5,  0.5,
    -0.5, -0.5,  0.5,   0.5,  0.5,  0.5,  -0.5,  0.5,  0.5,
    # Back (-Z)
     0.5, -0.5, -0.5,  -0.5, -0.5, -0.5,  -0.5,  0.5, -0.5,
     0.5, -0.5, -0.5,  -0.5,  0.5, -0.5,   0.5,  0.5, -0.5,
    # Left (-X)
    -0.5, -0.5, -0.5,  -0.5, -0.5,  0.5,  -0.5,  0.5,  0.5,
    -0.5, -0.5, -0.5,  -0.5,  0.5,  0.5,  -0.5,  0.5, -0.5,
    # Right (+X)
     0.5, -0.5,  0.5,   0.5, -0.5, -0.5,   0.5,  0.5, -0.5,
     0.5, -0.5,  0.5,   0.5,  0.5, -0.5,   0.5,  0.5,  0.5,
    # Top (+Y)
    -0.5,  0.5,  0.5,   0.5,  0.5,  0.5,   0.5,  0.5, -0.5,
    -0.5,  0.5,  0.5,   0.5,  0.5, -0.5,  -0.5,  0.5, -0.5,
    # Bottom (-Y)
    -0.5, -0.5, -0.5,   0.5, -0.5, -0.5,   0.5, -0.5,  0.5,
    -0.5, -0.5, -0.5,   0.5, -0.5,  0.5,  -0.5, -0.5,  0.5,
], dtype="f4")

edge_vertices = np.array([
    -0.5, -0.5, -0.5,   0.5, -0.5, -0.5,
     0.5, -0.5, -0.5,   0.5, -0.5,  0.5,
     0.5, -0.5,  0.5,  -0.5, -0.5,  0.5,
    -0.5, -0.5,  0.5,  -0.5, -0.5, -0.5,
    -0.5,  0.5, -0.5,   0.5,  0.5, -0.5,
     0.5,  0.5, -0.5,   0.5,  0.5,  0.5,
     0.5,  0.5,  0.5,  -0.5,  0.5,  0.5,
    -0.5,  0.5,  0.5,  -0.5,  0.5, -0.5,
    -0.5, -0.5, -0.5,  -0.5,  0.5, -0.5,
     0.5, -0.5, -0.5,   0.5,  0.5, -0.5,
     0.5, -0.5,  0.5,   0.5,  0.5,  0.5,
    -0.5, -0.5,  0.5,  -0.5,  0.5,  0.5,
], dtype="f4")

vao = ctx.vertex_array(prog_3d, [(ctx.buffer(vertices.tobytes()), "3f", "in_pos")])
edge_vao = ctx.vertex_array(prog_3d, [(ctx.buffer(edge_vertices.tobytes()), "3f", "in_pos")])
grid_vao = create_grid_vao(ctx, prog_3d, half_size=10.0, step=1.0)

hud_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
font = pygame.font.SysFont(None, 22)
hud_tex = ctx.texture((WIDTH, HEIGHT), 4)
hud_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)

quad_verts = np.array([
    -1.0, -1.0,  0.0, 0.0,
     1.0, -1.0,  1.0, 0.0,
     1.0,  1.0,  1.0, 1.0,
    -1.0, -1.0,  0.0, 0.0,
     1.0,  1.0,  1.0, 1.0,
    -1.0,  1.0,  0.0, 1.0,
], dtype="f4")
quad_vao = ctx.vertex_array(
    prog_2d,
    [(ctx.buffer(quad_verts.tobytes()), "2f 2f", "in_pos", "in_uv")],
)

proj = Matrix44.perspective_projection(45.0, WIDTH / HEIGHT, 0.1, 100.0)
model = Matrix44.identity()
cam_pos = np.array([2.0, 1.5, 2.5], dtype="f4")
world_up = np.array([0.0, 1.0, 0.0], dtype="f4")
yaw = math.radians(-130.0)
pitch = math.radians(-15.0)
sensitivity = 0.0015
looking = False
clock = pygame.time.Clock()

while True:
    dt = clock.tick(60) / 1000.0

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
            looking = True
        elif event.type == pygame.MOUSEBUTTONUP and event.button == 3:
            looking = False
        elif event.type == pygame.MOUSEMOTION and looking:
            dx, dy = event.rel
            yaw -= dx * sensitivity
            pitch -= dy * sensitivity
            pitch = max(-math.pi / 2 + 0.05, min(math.pi / 2 - 0.05, pitch))

    cos_p = math.cos(pitch)
    forward = np.array([
        cos_p * math.cos(yaw),
        math.sin(pitch),
        cos_p * math.sin(yaw),
    ], dtype="f4")
    f_len = np.linalg.norm(forward)
    if f_len > 1e-6:
        forward /= f_len

    flat_forward = np.array([forward[0], 0.0, forward[2]], dtype="f4")
    ff_len = np.linalg.norm(flat_forward)
    if ff_len > 1e-6:
        flat_forward /= ff_len

    right = np.cross(flat_forward, world_up)
    r_len = np.linalg.norm(right)
    if r_len > 1e-6:
        right /= r_len

    keys = pygame.key.get_pressed()
    speed = 3.0 * dt
    move = np.zeros(3, dtype="f4")
    if keys[pygame.K_w] or keys[pygame.K_UP]:
        move += flat_forward
    if keys[pygame.K_s] or keys[pygame.K_DOWN]:
        move -= flat_forward
    if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
        move += right
    if keys[pygame.K_a] or keys[pygame.K_LEFT]:
        move -= right
    if keys[pygame.K_e] or keys[pygame.K_SPACE]:
        move += world_up
    if keys[pygame.K_q] or keys[pygame.K_LSHIFT]:
        move -= world_up

    m_len = np.linalg.norm(move)
    if m_len > 0:
        cam_pos += (move / m_len) * speed

    view = Matrix44.look_at(cam_pos, cam_pos + forward, world_up)
    mvp = (proj * view * model).astype("f4")

    ctx.enable(moderngl.DEPTH_TEST)
    ctx.clear(0.1, 0.1, 0.12, 1.0)
    prog_3d["u_mvp"].write(mvp.tobytes())

    prog_3d["u_color"].value = (0.25, 0.28, 0.34, 1.0)
    grid_vao.render(moderngl.LINES)

    ctx.polygon_offset = (1.0, 1.0)
    prog_3d["u_color"].value = (0.2, 0.7, 1.0, 1.0)
    vao.render(moderngl.TRIANGLES)

    ctx.polygon_offset = (0.0, 0.0)
    prog_3d["u_color"].value = (0.05, 0.08, 0.12, 1.0)
    edge_vao.render(moderngl.LINES)

    hud_surface.fill((0, 0, 0, 0))
    pygame.draw.rect(hud_surface, (255, 255, 255), ((0, 0), (WIDTH, 40)), 0)
    pygame.draw.rect(hud_surface, (0, 0, 0), ((0, 0), (WIDTH, 40)), 2)
    info = (
        f"Pos: ({cam_pos[0]:.2f}, {cam_pos[1]:.2f}, {cam_pos[2]:.2f})  "
        f"Yaw: {math.degrees(yaw):.1f} deg  Pitch: {math.degrees(pitch):.1f} deg"
    )
    hud_surface.blit(font.render(info, True, (0, 0, 0)), (16, 12))

    flipped = pygame.transform.flip(hud_surface, False, True)
    hud_tex.write(pygame.image.tobytes(flipped, "RGBA"))

    ctx.disable(moderngl.DEPTH_TEST)
    hud_tex.use(location=0)
    prog_2d["u_tex"].value = 0
    quad_vao.render(moderngl.TRIANGLES)

    pygame.display.flip()