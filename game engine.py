import math
import sys
import numpy as np
import pygame
import moderngl
from pyrr import Matrix44, Vector4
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
    return [quad[0], quad[1], quad[2], quad[0], quad[2], quad[3]]


class Cuboid:
    def __init__(
        self,
        ctx,
        prog,
        corners,
        color=(0.2, 0.7, 1.0, 1.0),
        edge_color=(0.05, 0.08, 0.12, 1.0),
        model=None,
        label=None,
    ):
        self.ctx = ctx
        self.prog = prog
        self.corners = np.asarray(corners, dtype="f4")
        self.color = tuple(color)
        self.edge_color = tuple(edge_color)
        self.label = label
        self.model = (
            np.asarray(model, dtype="f4")
            if model is not None
            else Matrix44.identity(dtype="f4")
        )

        xs = self.corners[:, 0]
        ys = self.corners[:, 1]
        zs = self.corners[:, 2]

        # (axis_values, plane_value, ccw_flag, outward_normal)
        face_specs = [
            (zs, np.max(zs), True,  (0.0, 0.0, 1.0)),
            (zs, np.min(zs), False, (0.0, 0.0, -1.0)),
            (xs, np.max(xs), True,  (1.0, 0.0, 0.0)),
            (xs, np.min(xs), False, (-1.0, 0.0, 0.0)),
            (ys, np.max(ys), False, (0.0, 1.0, 0.0)),
            (ys, np.min(ys), True,  (0.0, -1.0, 0.0)),
        ]

        tri_pts = []
        norm_pts = []
        for axis_vals, plane_val, ccw, normal in face_specs:
            face = self.corners[np.isclose(axis_vals, plane_val, atol=1e-5)]
            if len(face) != 4:
                raise ValueError(
                    f"Expected 4 corners on plane {plane_val}, got {len(face)}"
                )
            order = [0, 1, 3, 2] if ccw else [0, 2, 3, 1]
            tri_pts.extend(quad_to_triangles(face[order]))
            norm_pts.extend([normal] * 6)

        self.vertices = np.array(tri_pts, dtype="f4").flatten()
        self.normals = np.array(norm_pts, dtype="f4").flatten()

        # General edge extraction for any box dimensions
        spans = {
            0: float(np.max(xs) - np.min(xs)),
            1: float(np.max(ys) - np.min(ys)),
            2: float(np.max(zs) - np.min(zs)),
        }
        edge_pts = []
        n = len(self.corners)
        for i in range(n):
            for j in range(i + 1, n):
                diff = np.abs(self.corners[i] - self.corners[j])
                non_zero = np.where(diff > 1e-5)[0]
                if len(non_zero) == 1:
                    ax = int(non_zero[0])
                    if np.isclose(diff[ax], spans[ax], atol=1e-5):
                        edge_pts.append(self.corners[i])
                        edge_pts.append(self.corners[j])

        self.edge_vertices = np.array(edge_pts, dtype="f4").flatten()

        vbo = self.ctx.buffer(self.vertices.tobytes())
        norm_vbo = self.ctx.buffer(self.normals.tobytes())
        self.vao = self.ctx.vertex_array(
            self.prog,
            [
                (vbo, "3f", "in_pos"),
                (norm_vbo, "3f", "in_normal"),
            ],
        )

        edge_vbo = self.ctx.buffer(self.edge_vertices.tobytes())
        self.edge_vao = self.ctx.vertex_array(
            self.prog, [(edge_vbo, "3f", "in_pos")]
        )

    def draw(
        self,
        proj,
        view,
        model=None,
        is_selected=False,
        selected_edge_color=(1.0, 0.9, 0.1, 1.0),
    ):
        active_model = (
            self.model if model is None else np.asarray(model, dtype="f4")
        )
        mvp = (proj * view * active_model).astype("f4")

        self.prog["u_mvp"].write(mvp.tobytes())
        self.prog["u_model"].write(active_model.tobytes())
        self.prog["u_light_dir"].value = (0.0, 1.0, 0.0)

        # 1. Solid shaded faces (pushed back slightly so edges don't Z-fight)
        self.ctx.polygon_offset = (1.0, 1.0)
        self.prog["u_shade_strength"].value = 1.0
        self.prog["u_color"].value = tuple(self.color)
        self.vao.render(moderngl.TRIANGLES)

        # 2. Unshaded wireframe outline on top (yellow when selected)
        self.ctx.polygon_offset = (0.0, 0.0)
        self.prog["u_shade_strength"].value = 0.0
        outline_col = selected_edge_color if is_selected else self.edge_color
        self.prog["u_color"].value = tuple(outline_col)
        self.edge_vao.render(moderngl.LINES)


def ray_hit_horizontal_plane(
    mx: float,
    my: float,
    cam_pos,
    view,
    proj,
    width: int,
    height: int,
    plane_y: float = 0.0,
    x_bounds: tuple[float, float] | None = (-8.0, 8.0),
    z_bounds: tuple[float, float] | None = (-8.0, 8.0),
) -> np.ndarray | None:
    if width <= 0 or height <= 0:
        return None

    cam_vec = np.asarray(cam_pos, dtype="f4").reshape(3)

    # Screen (0..width, 0..height, y-down) -> NDC (-1..1, -1..1, y-up)
    ndc_x = (2.0 * float(mx) / float(width)) - 1.0
    ndc_y = 1.0 - (2.0 * float(my) / float(height))

    # Inverse of (proj * view) maps clip/NDC space back to world space
    vp_mat = np.asarray(proj * view, dtype="f4")
    inv_vp = np.asarray(Matrix44(vp_mat).inverse, dtype="f4")

    # Point on the far clip plane (ndc_z = 1.0) in homogeneous world space
    far_clip = np.array([ndc_x, ndc_y, 1.0, 1.0], dtype="f4")
    far_world_h = far_clip @ inv_vp
    if abs(float(far_world_h[3])) <= 1e-7:
        return None
    far_world = far_world_h[:3] / float(far_world_h[3])

    ray_dir = far_world - cam_vec
    ray_len = float(np.linalg.norm(ray_dir))
    if ray_len <= 1e-7:
        return None
    ray_dir /= ray_len

    # Intersect ray: P(t) = cam_vec + t * ray_dir with horizontal plane y = plane_y
    denom = float(ray_dir[1])
    if abs(denom) <= 1e-6:
        return None

    t = (float(plane_y) - float(cam_vec[1])) / denom
    if t <= 1e-4:
        return None

    hit = (cam_vec + t * ray_dir).astype("f4").reshape(3)

    if x_bounds is not None:
        if not (min(x_bounds) <= float(hit[0]) <= max(x_bounds)):
            return None
    if z_bounds is not None:
        if not (min(z_bounds) <= float(hit[2]) <= max(z_bounds)):
            return None

    return hit

def normalize_model_matrix(model):
    if model is None:
        return Matrix44.identity(dtype="f4")
    arr = np.asarray(model, dtype="f4")
    if arr.shape == (3,):
        return Matrix44.from_translation(arr, dtype="f4")
    if arr.shape == (4, 4):
        return arr
    raise ValueError(f"Expected model to be None, a (3,) translation, or a (4,4) matrix, got shape {arr.shape}")

def corners_to_world(corners, model=None):
    corners_arr = np.asarray(corners, dtype="f4")
    model_mat = normalize_model_matrix(model)
    ones = np.ones((len(corners_arr), 1), dtype="f4")
    homogeneous = np.hstack([corners_arr, ones])
    world_h = homogeneous @ model_mat
    return world_h[:, :3]

def world_to_screen(world_pos, view, proj, width, height):
    # world_pos: (x, y, z)
    clip = proj * view * Vector4([world_pos[0], world_pos[1], world_pos[2], 1.0], dtype="f4")
    if clip.w <= 0:
        return None  # Behind the camera
    ndc_x = clip.x / clip.w
    ndc_y = clip.y / clip.w
    sx = (ndc_x * 0.5 + 0.5) * width
    sy = (1.0 - (ndc_y * 0.5 + 0.5)) * height  # Top-left origin (like Pygame/window coords)
    return sx, sy

def point_in_polygon_2d(mx: float, my: float, poly: list[tuple[float, float]]) -> bool:
    n = len(poly)
    if n < 3:
        return False
    inside = False
    px, py = float(mx), float(my)
    j = n - 1
    for i in range(n):
        xi, yi = poly[i]
        xj, yj = poly[j]
        intersect = ((yi > py) != (yj > py)) and (
            px < (xj - xi) * (py - yi) / ((yj - yi) if abs(yj - yi) > 1e-9 else 1e-9) + xi
        )
        if intersect:
            inside = not inside
        j = i
    return inside

def translate(tx, ty, tz):
     return Matrix44.from_translation([tx, ty, tz], dtype="f4")

def scale(sx, sy, sz):
    return Matrix44.from_scale([sx, sy, sz], dtype="f4")

def rotate(rx, ry, rz):
    rdx = Matrix44.from_x_rotation(math.radians(rx), dtype="f4")  # 20° around X
    rdy = Matrix44.from_y_rotation(math.radians(ry), dtype="f4")  # 45° around Y
    rdz = Matrix44.from_z_rotation(math.radians(rz), dtype="f4")  # 10° around Z

    return (rdz * rdy * rdx).astype("f4")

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
            in vec3 in_normal;

            uniform mat4 u_mvp;
            uniform mat4 u_model;
            uniform vec3 u_light_dir;
            uniform float u_shade_strength;

            out float v_shade;

            void main() {
                gl_Position = u_mvp * vec4(in_pos, 1.0);
                vec3 world_norm = normalize(transpose(inverse(mat3(u_model))) * in_normal);
                float ndotl = max(dot(world_norm, normalize(u_light_dir)), 0.0);
                float lit = 0.45 + 0.55 * ndotl;
                v_shade = mix(1.0, lit, u_shade_strength);
            }
        """,
        fragment_shader="""
            #version 330
            in float v_shade;
            uniform vec4 u_color;
            out vec4 fragColor;

            void main() {
                fragColor = vec4(u_color.rgb * v_shade, u_color.a);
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
    cam_target = np.array([0.0, 0.0, 0.0], dtype="f4")
    world_up = np.array([0.0, 1.0, 0.0], dtype="f4")
    yaw = math.radians(-130.0)
    pitch = math.radians(-15.0)
    sensitivity = 0.0015
    looking = False
    clock = pygame.time.Clock()
    floor_corners = np.array(list(itertools.product((8, -8), (0, -0.5),(8, -8))), dtype="f4")
    floor = Cuboid(ctx, prog_3d, floor_corners, color=(0.5, 0.5, 0.5, 1.0), label="floor")
    cube_1_corners = np.array(list(itertools.product((1, -1), (1, 3),(1, -1))), dtype="f4")
    cube_1 = Cuboid(ctx, prog_3d, cube_1_corners, color=(0.0, 0.0, 1.0, 0.5), label="cube 1")
    cuboids = [
        floor,
        cube_1
    ]
    selected_label = None
    selected_anchor_world = None
    # Initialized before the loop so `view` is always defined
    view = Matrix44.look_at(cam_pos, cam_target, world_up)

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
            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                best_dist = float("inf")
                selected_label = None
                selected_anchor_world = None

                for item in cuboids:
                    if item is None:
                        continue
                    cuboid = item
                    is_sel = (selected_label is not None) and (getattr(cuboid, "label", None) == selected_label)
                    cuboid.draw(proj, view, model=cuboid.model, is_selected=is_sel)
                    label = getattr(cuboid, "label", None)
                    if str(label).lower() == "floor":
                        hit = ray_hit_horizontal_plane(
                            mx, my, cam_pos, view, proj, WIDTH, HEIGHT,
                            plane_y=0.0, x_bounds=(-8.0, 8.0), z_bounds=(-8.0, 8.0)
                        )
                        if hit is None:
                            continue
                        center_world = hit
                    else:
                        world_corners = corners_to_world(cuboid.corners, model)
                        screen_pts = [
                            world_to_screen(corner, view, proj, WIDTH, HEIGHT)
                            for corner in world_corners
                        ]
                        valid_pts = [p for p in screen_pts if p is not None]
                        if not (len(valid_pts) >= 3 and point_in_polygon_2d(mx, my, valid_pts)):
                            continue
                        center_world = np.asarray(np.mean(world_corners, axis=0), dtype="f4").reshape(3)

                    cam_vec = np.asarray(cam_pos, dtype="f4").reshape(3)
                    dist = float(np.linalg.norm(center_world - cam_vec))
                    if dist < best_dist:
                        best_dist = dist
                        selected_label = label
                        selected_anchor_world = center_world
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

        world_model = Matrix44.identity(dtype="f4")
        world_mvp = (proj * view * world_model).astype("f4")

        # Snapped ground grid dropped slightly below y=0 so bottom edges stay clear
        step = 1.0
        snap_x = math.floor(cam_pos[0] / step) * step
        snap_z = math.floor(cam_pos[2] / step) * step
        grid_model = Matrix44.from_translation([snap_x, -0.002, snap_z], dtype="f4")
        grid_mvp = (proj * view * grid_model).astype("f4")

        ctx.enable(moderngl.DEPTH_TEST)
        ctx.clear(0.1, 0.1, 0.12, 1.0)

        # Shared unlit defaults for grid and origin axes
        prog_3d["u_model"].write(world_model.tobytes())
        prog_3d["u_light_dir"].value = (0.5, 1.0, 0.7)
        prog_3d["u_shade_strength"].value = 0.0

        # 1. Ground grid
        prog_3d["u_mvp"].write(grid_mvp.tobytes())
        prog_3d["u_color"].value = (0.25, 0.28, 0.34, 1.0)
        grid_vao.render(moderngl.LINES)

        # 2. Origin axes
        prog_3d["u_mvp"].write(world_mvp.tobytes())
        prog_3d["u_color"].value = (0.85, 0.90, 1.0, 1.0)
        origin_axes_vao.render(moderngl.LINES)

        # 3. Cuboids: opaque first, semi-transparent after
        valid_cuboids = [c for c in cuboids if c is not None]
        opaque_cuboids = [c for c in valid_cuboids if c.color[3] >= 0.999]
        transparent_cuboids = [c for c in valid_cuboids if c.color[3] < 0.999]

        for cuboid in opaque_cuboids + transparent_cuboids:
            is_sel = (selected_label is not None) and (
                    getattr(cuboid, "label", None) == selected_label
            )
            cuboid.draw(proj, view, is_selected=is_sel)

        # 4. 2D HUD overlay pass (keep DEPTH_TEST off only here)
        ctx.disable(moderngl.DEPTH_TEST)
        hud_tex.use(location=0)
        prog_2d["u_tex"].value = 0
        quad_vao.render(moderngl.TRIANGLES)

        hud_surface.fill((0, 0, 0, 0))
        pygame.draw.rect(hud_surface, (255, 255, 255), ((0, 0), (WIDTH, 40)), 0)
        pygame.draw.rect(hud_surface, (0, 0, 0), ((0, 0), (WIDTH, 40)), 2)
        info = (
            f"Pos: ({cam_pos[0]:.2f}, {cam_pos[1]:.2f}, {cam_pos[2]:.2f})  "
            f"Yaw: {math.degrees(yaw):.1f} deg  Pitch: {math.degrees(pitch):.1f} deg"
        )
        hud_surface.blit(font.render(info, True, (255, 255, 255)), (600, 730))
        if selected_label is not None and selected_anchor_world is not None:
            label_pos = world_to_screen(selected_anchor_world, view, proj, WIDTH, HEIGHT)
            if label_pos is not None:
                lx, ly = int(label_pos[0]), int(label_pos[1])
                text_surf = font.render(selected_label, True, (255, 255, 255), (20, 20, 25))
                hud_surface.blit(text_surf, (lx, ly))

        flipped = pygame.transform.flip(hud_surface, False, True)
        hud_tex.write(pygame.image.tobytes(flipped, "RGBA"))


        pygame.display.flip()