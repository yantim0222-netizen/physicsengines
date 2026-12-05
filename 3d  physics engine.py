import math
import sys
import numpy as np
import pygame
import moderngl
from pyrr import Matrix44, Quaternion
import itertools


def build_grid_vao(ctx, prog, half_size=60.0, step=1.0):
    lines = []
    coords = np.arange(-half_size, half_size + 1e-6, step, dtype="f4")
    for c in coords:
        lines.extend([c, 0.0, -half_size, c, 0.0, half_size])
        lines.extend([-half_size, 0.0, c, half_size, 0.0, c])
    vbo = ctx.buffer(np.array(lines, dtype="f4").tobytes())
    return ctx.vertex_array(prog, [(vbo, "3f", "in_pos")])

def build_origin_axes_vao(ctx, prog, extent=60.0):
    y_eps = 0.001
    lines = np.array([
        -extent, y_eps, 0.0,    extent, y_eps, 0.0,
         0.0, -extent, 0.0,     0.0,  extent, 0.0,
         0.0, y_eps, -extent,    0.0, y_eps,  extent,
    ], dtype="f4")
    vbo = ctx.buffer(lines.tobytes())
    return ctx.vertex_array(prog, [(vbo, "3f", "in_pos")])

def quad_to_triangles(quad):
    # quad has 4 points in perimeter order: [p0, p1, p2, p3]
    return [quad[0], quad[1], quad[2], quad[0], quad[2], quad[3]]

class Cuboid:
    def __init__(self, ctx, prog, corners, color=(0.2, 0.7, 1.0, 1.0), edge_color=(0.05, 0.08, 0.12, 1.0)):
        self.ctx = ctx
        self.prog = prog
        self.corners = np.asarray(corners, dtype="f4")
        self.color = color
        self.edge_color = edge_color

        tri_pts = []
        for z_val, ccw in [(0.5, True), (-0.5, False)]:
            face = self.corners[self.corners[:, 2] == z_val]
            order = [0, 1, 3, 2] if ccw else [0, 2, 3, 1]
            tri_pts.extend(quad_to_triangles(face[order]))

        for x_val, ccw in [(0.5, True), (-0.5, False)]:
            face = self.corners[self.corners[:, 0] == x_val]
            order = [0, 1, 3, 2] if ccw else [0, 2, 3, 1]
            tri_pts.extend(quad_to_triangles(face[order]))

        for y_val, ccw in [(0.5, False), (-0.5, True)]:
            face = self.corners[self.corners[:, 1] == y_val]
            order = [0, 1, 3, 2] if ccw else [0, 2, 3, 1]
            tri_pts.extend(quad_to_triangles(face[order]))

        self.vertices = np.array(tri_pts, dtype="f4").flatten()

        edge_pts = []
        for i in range(len(self.corners)):
            for j in range(i + 1, len(self.corners)):
                diff = np.abs(self.corners[i] - self.corners[j])
                if np.isclose(np.sum(diff), 1.0) and np.max(diff) > 0.9:
                    edge_pts.append(self.corners[i])
                    edge_pts.append(self.corners[j])

        self.edge_vertices = np.array(edge_pts, dtype="f4").flatten()

        vbo = self.ctx.buffer(self.vertices.tobytes())
        self.vao = self.ctx.vertex_array(self.prog, [(vbo, "3f", "in_pos")])

        edge_vbo = self.ctx.buffer(self.edge_vertices.tobytes())
        self.edge_vao = self.ctx.vertex_array(self.prog, [(edge_vbo, "3f", "in_pos")])

    def draw(self, proj, view, model=None):
        if model is None:
            model = Matrix44.identity(dtype="f4")

        mvp = (proj * view * model).astype("f4")
        self.prog["u_mvp"].write(mvp.tobytes())

        self.ctx.polygon_offset = (1.0, 1.0)
        self.prog["u_color"].value = self.color
        self.vao.render(moderngl.TRIANGLES)

        self.ctx.polygon_offset = (0.0, 0.0)
        self.prog["u_color"].value = self.edge_color
        self.edge_vao.render(moderngl.LINES)



if __name__ == "__main__":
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
    grid_vao = build_grid_vao(ctx, prog_3d, half_size=10.0, step=1.0)
    origin_axes_vao = build_origin_axes_vao(ctx, prog_3d, extent=60.0)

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
    vals = (-0.5, 0.5)
    corners = np.array(list(itertools.product(vals, vals, vals)), dtype="f4")
    floor = Cuboid(ctx, prog_3d, corners, color=(0.2, 0.7, 1.0, 1.0))
    t1 = Matrix44.from_translation([0.0, 0.5, 0.0], dtype="f4")

    s2 = Matrix44.from_scale([1.5, 1.0, 1.5], dtype="f4")
    t2 = Matrix44.from_translation([2.5, 0.5, -1.0], dtype="f4")
    m2 = (t2 * s2).astype("f4")

    r3 = Matrix44.from_y_rotation(math.radians(35), dtype="f4")
    t3 = Matrix44.from_translation([-2.5, 0.5, -2.0], dtype="f4")
    m3 = (t3 * r3).astype("f4")
    cuboids = [
        (floor, s2)
    ]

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

        # World-space MVP for origin axes and cube at (0, 0, 0)
        model = Matrix44.identity(dtype="f4")
        mvp = (proj * view * model).astype("f4")

        # Snapped MVP for ground grid following `cam_pos` by `step`
        step = 1.0
        snap_x = math.floor(cam_pos[0] / step) * step
        snap_z = math.floor(cam_pos[2] / step) * step
        grid_model = Matrix44.from_translation([snap_x, 0.0, snap_z], dtype="f4")
        grid_mvp = (proj * view * grid_model).astype("f4")

        # 1. Render 3D scene with depth test on
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.clear(0.1, 0.1, 0.12, 1.0)

        # Snapped ground grid
        prog_3d["u_mvp"].write(grid_mvp.tobytes())
        prog_3d["u_color"].value = (0.25, 0.28, 0.34, 1.0)
        grid_vao.render(moderngl.LINES)

        # Brighter world origin axes at (0, 0, 0)
        prog_3d["u_mvp"].write(mvp.tobytes())
        prog_3d["u_color"].value = (0.85, 0.90, 1.0, 1.0)
        origin_axes_vao.render(moderngl.LINES)

        for cuboid, model in cuboids:
            cuboid.draw(proj, view, model=model)

        hud_surface.fill((0, 0, 0, 0))
        pygame.draw.rect(hud_surface, (255, 255, 255), ((0, 0), (WIDTH, 40)), 0)
        pygame.draw.rect(hud_surface, (0, 0, 0), ((0, 0), (WIDTH, 40)), 2)
        info = (
            f"Pos: ({cam_pos[0]:.2f}, {cam_pos[1]:.2f}, {cam_pos[2]:.2f})  "
            f"Yaw: {math.degrees(yaw):.1f} deg  Pitch: {math.degrees(pitch):.1f} deg"
        )
        hud_surface.blit(font.render(info, True, (255, 255, 255)), (600, 730))

        flipped = pygame.transform.flip(hud_surface, False, True)
        hud_tex.write(pygame.image.tobytes(flipped, "RGBA"))

        ctx.disable(moderngl.DEPTH_TEST)
        hud_tex.use(location=0)
        prog_2d["u_tex"].value = 0
        quad_vao.render(moderngl.TRIANGLES)

        pygame.display.flip()