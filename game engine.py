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
        -extent, y_eps, 0.0, extent, y_eps, 0.0,
        0.0, -extent, 0.0, 0.0, extent, 0.0,
        0.0, y_eps, -extent, 0.0, y_eps, extent,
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
            prog_shadow,
            corners,
            color=(0.2, 0.7, 1.0, 1.0),
            edge_color=(0.05, 0.08, 0.12, 1.0),
            model=None,
            label=None,
    ):
        self.ctx = ctx
        self.prog = prog
        self.prog_shadow = prog_shadow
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
            (zs, np.max(zs), True, (0.0, 0.0, 1.0)),
            (zs, np.min(zs), False, (0.0, 0.0, -1.0)),
            (xs, np.max(xs), True, (1.0, 0.0, 0.0)),
            (xs, np.min(xs), False, (-1.0, 0.0, 0.0)),
            (ys, np.max(ys), False, (0.0, 1.0, 0.0)),
            (ys, np.min(ys), True, (0.0, -1.0, 0.0)),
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
            0: float(np.max(xs)) - float(np.min(xs)),
            1: float(np.max(ys)) - float(np.min(ys)),
            2: float(np.max(zs)) - float(np.min(zs)),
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

        self.shadow_vao = self.ctx.vertex_array(
            prog_shadow,
            [(vbo, "3f", "in_pos")],
        )

        edge_vbo = self.ctx.buffer(self.edge_vertices.tobytes())
        self.edge_vao = self.ctx.vertex_array(
            self.prog,
            [(edge_vbo, "3f", "in_pos")],
        )

    def draw(
            self,
            proj,
            view,
            model=None,
            is_selected=False,
            selected_edge_color=(1.0, 0.9, 0.1, 1.0),
    ):
        raw_model = self.model if model is None else model
        active_model = (
            Matrix44.identity(dtype="f4")
            if raw_model is None
            else np.asarray(raw_model, dtype="f4")
        )
        mvp = (proj * view * active_model).astype("f4")

        self.prog["u_mvp"].write(mvp.tobytes())
        self.prog["u_model"].write(active_model.tobytes())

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
            uniform mat4 u_light_space;

            out vec3 v_world_pos;
            out vec3 v_world_norm;
            out vec4 v_light_pos;

            void main() {
                vec4 world_pos = u_model * vec4(in_pos, 1.0);
                v_world_pos = world_pos.xyz;
                v_world_norm = normalize(transpose(inverse(mat3(u_model))) * in_normal);
                v_light_pos = u_light_space * world_pos;
                gl_Position = u_mvp * vec4(in_pos, 1.0);
            }
        """,
        fragment_shader="""
            #version 330
            in vec3 v_world_pos;
            in vec3 v_world_norm;
            in vec4 v_light_pos;

            uniform sampler2D u_shadow_map;
            uniform sampler2D u_trans_depth_map;  // nearest translucent surface depth (from light)
            uniform sampler2D u_trans_map;        // light let through there (1 - alpha)
            uniform vec4 u_color;
            uniform vec3 u_light_dir;
            uniform vec3 u_light_pos;
            uniform float u_point_light;
            uniform vec3 u_cam_pos;
            uniform float u_shade_strength;

            out vec4 fragColor;

            float calc_shadow(vec4 light_pos, vec3 N, vec3 L) {
                if (dot(N, L) <= 0.0) {
                    return 1.0;
                }

                vec3 proj_coords = light_pos.xyz / max(light_pos.w, 1e-6);
                proj_coords = proj_coords * 0.5 + 0.5;

                if (proj_coords.z > 1.0 || proj_coords.x < 0.0 || proj_coords.x > 1.0 ||
                    proj_coords.y < 0.0 || proj_coords.y > 1.0) {
                    return 1.0;
                }

                float bias = max(0.012 * (1.0 - dot(N, L)), 0.004);
                float shadow = 0.0;
                vec2 texel_size = 1.0 / textureSize(u_shadow_map, 0);

                for (int x = -1; x <= 1; ++x) {
                    for (int y = -1; y <= 1; ++y) {
                        float closest_depth = texture(
                            u_shadow_map,
                            proj_coords.xy + vec2(x, y) * texel_size
                        ).r;
                        shadow += (proj_coords.z - bias > closest_depth) ? 0.0 : 1.0;
                    }
                }
                return shadow / 9.0;
            }

            // How much light gets through translucent cubes: 1.0 = no tint, 0.0 = fully blocked
            float calc_transmit(vec4 light_pos, vec3 N, vec3 L) {
                vec3 proj_coords = light_pos.xyz / max(light_pos.w, 1e-6);
                proj_coords = proj_coords * 0.5 + 0.5;

                if (proj_coords.z > 1.0 || proj_coords.x < 0.0 || proj_coords.x > 1.0 ||
                    proj_coords.y < 0.0 || proj_coords.y > 1.0) {
                    return 1.0;
                }

                float bias = max(0.012 * (1.0 - max(dot(N, L), 0.0)), 0.004);
                float transmit = 0.0;
                vec2 texel_size = 1.0 / textureSize(u_trans_map, 0);

                for (int x = -1; x <= 1; ++x) {
                    for (int y = -1; y <= 1; ++y) {
                        vec2 uv = proj_coords.xy + vec2(x, y) * texel_size;
                        float trans_depth = texture(u_trans_depth_map, uv).r;
                        // Only tint fragments that are behind the translucent surface
                        transmit += (proj_coords.z - bias > trans_depth) ? texture(u_trans_map, uv).r : 1.0;
                    }
                }
                return transmit / 9.0;
            }

            void main() {
                if (u_shade_strength <= 0.001) {
                    fragColor = u_color;
                    return;
                }

                vec3 N = normalize(v_world_norm);
                vec3 V = normalize(u_cam_pos - v_world_pos);

                vec3 L;
                float attenuation = 1.0;
                float light_power = 0.65;
                float vis = 1.0;

                if (u_point_light > 0.5) {
                    vec3 to_light = u_light_pos - v_world_pos;
                    float dist = length(to_light);
                    L = (dist > 1e-6) ? (to_light / dist) : N;
                    attenuation = 1.0 / (1.0 + 0.04 * dist + 0.008 * dist * dist);
                    light_power = 1.4 * attenuation;
                    vis = calc_shadow(v_light_pos, N, L);
                } else {
                    L = normalize(u_light_dir);
                    vis = calc_shadow(v_light_pos, N, L);
                }
                // Translucent casters dim the light by their opacity instead of blocking it
                vis *= calc_transmit(v_light_pos, N, L);

                vec3 H = normalize(L + V);

                float up_t = N.y * 0.5 + 0.5;
                vec3 ambient_col = mix(vec3(0.28), vec3(0.52), up_t);

                float diff = max(dot(N, L), 0.0);
                float spec = pow(max(dot(N, H), 0.0), 32.0) * 0.22;

                vec3 lit_rgb = u_color.rgb * (ambient_col + vis * diff * light_power) + vec3(spec * vis * attenuation);
                vec3 final_rgb = mix(u_color.rgb, lit_rgb, u_shade_strength);
                fragColor = vec4(final_rgb, u_color.a);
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

    shadow_size = 1024  # 512 or 1024 instead of 2048 for lower fill cost
    shadow_depth = ctx.depth_texture((shadow_size, shadow_size))
    shadow_depth.compare_func = "None"
    shadow_fbo = ctx.framebuffer(depth_attachment=shadow_depth)

    # Second shadow map just for translucent cubes:
    # colour = how much light passes through (1 - alpha), depth = where that surface is
    trans_tex = ctx.texture((shadow_size, shadow_size), 1)
    trans_tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
    trans_depth = ctx.depth_texture((shadow_size, shadow_size))
    trans_depth.compare_func = "None"
    trans_fbo = ctx.framebuffer(color_attachments=[trans_tex], depth_attachment=trans_depth)

    prog_shadow = ctx.program(
        vertex_shader="""
            #version 330
            in vec3 in_pos;
            uniform mat4 u_light_mvp;
            void main() {
                gl_Position = u_light_mvp * vec4(in_pos, 1.0);
            }
        """,
        fragment_shader="""
            #version 330
            uniform float u_opacity;
            out vec4 fragColor;
            void main() {
                // Only used by the translucent pass; the opaque pass has no colour attachment
                fragColor = vec4(1.0 - u_opacity);
            }
        """,
    )

    grid_vao = build_grid_vao(ctx, prog_3d, half_size=10.0, step=1.0)
    origin_axes_vao = build_origin_axes_vao(ctx, prog_3d, extent=60.0)

    hud_surface = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    font = pygame.font.SysFont(None, 22)
    hud_tex = ctx.texture((WIDTH, HEIGHT), 4)
    hud_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)

    quad_verts = np.array([
        -1.0, -1.0, 0.0, 0.0,
        1.0, -1.0, 1.0, 0.0,
        1.0, 1.0, 1.0, 1.0,
        -1.0, -1.0, 0.0, 0.0,
        1.0, 1.0, 1.0, 1.0,
        -1.0, 1.0, 0.0, 1.0,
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
    floor_corners = np.array(list(itertools.product((8, -8), (0, -0.5), (8, -8))), dtype="f4")
    floor = Cuboid(ctx, prog_3d, prog_shadow, floor_corners, color=(0.5, 0.5, 0.5, 1.0), label="floor")
    print(
        floor.corners.min(axis=0),
        floor.corners.max(axis=0),
        floor.model
    )
    cube_1_corners = np.array(list(itertools.product((1, -1), (1, 3), (1, -1))), dtype="f4")
    cube_1 = Cuboid(ctx, prog_3d, prog_shadow, cube_1_corners, color=(0.0, 0.0, 1.0, 0.5), label="cube 1")
    cube_2_corners = np.array(list(itertools.product((4, 2), (0, 2), (1, -1))), dtype="f4")
    cube_2 = Cuboid(ctx, prog_3d, prog_shadow, cube_2_corners, color=(1.0, 0.3, 0.1, 1.0), label="cube 2")
    cuboids = [
        floor,
        cube_1,
        cube_2
    ]
    selected_label = None
    selected_anchor_world = None
    # Initialized before the loop so `view` is always defined
    view = Matrix44.look_at(cam_pos, cam_target, world_up)

    camera_light = False
    world_light_dir = np.array([0.5, 1.0, 0.7], dtype="f4")
    world_light_dir /= np.linalg.norm(world_light_dir)

    frame_count = 0
    last_cam_pos = None

    while True:
        dt = clock.tick(60) / 1000.0

        # 1. Events (Quit, Camera Light Toggle 'L', Right-Click Look, Left-Click Pick)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            elif event.type == pygame.KEYDOWN and event.key == pygame.K_l:
                camera_light = not camera_light
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                looking = True
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 3:
                looking = False
            elif event.type == pygame.MOUSEMOTION and looking:
                dx, dy = event.rel
                yaw -= dx * sensitivity
                pitch -= dy * sensitivity
                pitch = max(-math.pi / 2 + 0.05, min(math.pi / 2 - 0.05, pitch))
            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                mx, my = event.pos
                best_dist: float = float("inf")
                selected_label = None
                selected_anchor_world = None

                for cuboid in [c for c in cuboids if c is not None]:
                    active_model = np.asarray(cuboid.model, dtype="f4")
                    label = getattr(cuboid, "label", None)

                    if str(label).lower() == "floor":
                        hit = ray_hit_horizontal_plane(
                            float(mx),
                            float(my),
                            cam_pos,
                            view,
                            proj,
                            WIDTH,
                            HEIGHT,
                            plane_y=0.0,
                            x_bounds=(-8.0, 8.0),
                            z_bounds=(-8.0, 8.0),
                        )
                        if hit is None:
                            continue
                        center_world = hit
                    else:
                        world_corners = corners_to_world(cuboid.corners, active_model)
                        screen_pts = [
                            world_to_screen(corner, view, proj, WIDTH, HEIGHT)
                            for corner in world_corners
                        ]
                        valid_pts: list[tuple[float | int, float | int]] = [
                            (float(p[0]), float(p[1]))
                            for p in screen_pts
                            if p is not None
                        ]
                        if not (len(valid_pts) >= 3 and point_in_polygon_2d(float(mx), float(my), valid_pts)):
                            continue
                        center_world = np.asarray(np.mean(world_corners, axis=0), dtype="f4").reshape(3)

                    cam_vec = np.asarray(cam_pos, dtype="f4").reshape(3)
                    dist = float(np.linalg.norm(center_world - cam_vec))
                    if dist < best_dist:
                        best_dist = dist
                        selected_label = label
                        selected_anchor_world = center_world

        # 2. Camera Vectors, Movement & View Matrix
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

        if camera_light:
            # Over-the-shoulder light attached to cam_pos so walking/strafing shifts shadows
            cam_arr = np.asarray(cam_pos, dtype="f4").reshape(3)
            shoulder_light_pos = cam_arr + np.array([0.0, 2.5, 0.0], dtype="f4")

            # Aim toward scene center (or ahead of camera) so walking around shifts shadow angles
            target_pt = np.array([0.0, 0.0, 0.0], dtype="f4")
            to_target = target_pt - shoulder_light_pos
            dist_t = float(np.linalg.norm(to_target))
            dir_to_scene = (
                (to_target / dist_t).astype("f4")
                if dist_t > 1e-6
                else np.array([0.0, -0.5, -0.866], dtype="f4")
            )

            up_vec = (
                np.array([0.0, 0.0, 1.0], dtype="f4")
                if abs(float(dir_to_scene[1])) > 0.99
                else np.array([0.0, 1.0, 0.0], dtype="f4")
            )

            half_extent = 15.0
            light_view = Matrix44.look_at(shoulder_light_pos, target_pt, up_vec, dtype="f4")
            light_proj = Matrix44.orthogonal_projection(
                -half_extent, half_extent, -half_extent, half_extent, 0.5, 60.0, dtype="f4"
            )
            light_space = (light_proj * light_view).astype("f4")
            active_light_pos = shoulder_light_pos
        else:
            dir_vec = np.asarray(world_light_dir, dtype="f4")
            ld_len = float(np.linalg.norm(dir_vec))
            active_light_dir = (
                (dir_vec / ld_len).astype("f4")
                if ld_len > 1e-6
                else np.array([0.5, 1.0, 0.7], dtype="f4")
            )
            active_light_dir /= float(np.linalg.norm(active_light_dir))

            up_vec = (
                np.array([0.0, 0.0, 1.0], dtype="f4")
                if abs(float(active_light_dir[1])) > 0.99
                else np.array([0.0, 1.0, 0.0], dtype="f4")
            )

            half_extent = 15.0
            light_pos = (active_light_dir * 20.0).astype("f4")
            light_view = Matrix44.look_at(light_pos, [0.0, 0.0, 0.0], up_vec, dtype="f4")
            light_proj = Matrix44.orthogonal_projection(
                -half_extent, half_extent, -half_extent, half_extent, 1.0, 60.0, dtype="f4"
            )
            light_space = (light_proj * light_view).astype("f4")
            active_light_pos = np.asarray(cam_pos, dtype="f4").reshape(3)

        valid_cuboids = [c for c in cuboids if c is not None]
        # Opaque cubes block light fully; translucent ones only dim it
        opaque_cuboids = [c for c in valid_cuboids if c.color[3] >= 0.999]
        transparent_cuboids = [c for c in valid_cuboids if c.color[3] < 0.999]

        frame_count += 1

        cam_pos_arr = np.asarray(cam_pos, dtype="f4").reshape(3)
        cam_moved = (last_cam_pos is None) or (float(np.linalg.norm(cam_pos_arr - last_cam_pos)) > 1e-4)
        need_shadow_update = cam_moved or (frame_count % 2 == 0)

        if need_shadow_update:
            last_cam_pos = cam_pos_arr.copy()
            shadow_fbo.use()
            ctx.viewport = (0, 0, shadow_size, shadow_size)
            ctx.enable(moderngl.DEPTH_TEST)
            ctx.clear(depth=1.0)

            for cuboid in opaque_cuboids:
                raw_model = cuboid.model
                active_model = (
                    Matrix44.identity(dtype="f4")
                    if raw_model is None
                    else np.asarray(raw_model, dtype="f4")
                )
                light_mvp = (light_space * active_model).astype("f4")
                prog_shadow["u_light_mvp"].write(light_mvp.tobytes())
                cuboid.shadow_vao.render(moderngl.TRIANGLES)

        # 3. Pass 1: Shadow Depth Map
        shadow_fbo.use()
        ctx.viewport = (0, 0, shadow_size, shadow_size)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.clear(depth=1.0)

        prog_shadow["u_opacity"].value = 1.0
        for cuboid in opaque_cuboids:
            active_model = np.asarray(cuboid.model, dtype="f4")
            light_mvp = (light_space * active_model).astype("f4")
            prog_shadow["u_light_mvp"].write(light_mvp.tobytes())
            cuboid.shadow_vao.render(moderngl.TRIANGLES)

        # 3b. Translucent shadow map: store (1 - alpha) of the translucent surface nearest the light.
        # Starts white (1.0 = all light gets through). MIN blending keeps the darkest value,
        # so a cube's front and back faces don't double the shadow.
        trans_fbo.use()
        ctx.viewport = (0, 0, shadow_size, shadow_size)
        ctx.clear(1.0, 1.0, 1.0, 1.0, depth=1.0)
        ctx.blend_equation = moderngl.MIN
        for cuboid in transparent_cuboids:
            active_model = np.asarray(cuboid.model, dtype="f4")
            light_mvp = (light_space * active_model).astype("f4")
            prog_shadow["u_light_mvp"].write(light_mvp.tobytes())
            prog_shadow["u_opacity"].value = float(cuboid.color[3])
            cuboid.shadow_vao.render(moderngl.TRIANGLES)
        ctx.blend_equation = moderngl.FUNC_ADD

        # 4. Pass 2: Main 3D Scene
        ctx.screen.use()
        ctx.viewport = (0, 0, WIDTH, HEIGHT)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.clear(0.1, 0.1, 0.12, 1.0)

        shadow_depth.use(location=1)
        prog_3d["u_shadow_map"].value = 1
        trans_depth.use(location=2)
        prog_3d["u_trans_depth_map"].value = 2
        trans_tex.use(location=3)
        prog_3d["u_trans_map"].value = 3
        prog_3d["u_light_space"].write(light_space.tobytes())
        prog_3d["u_light_dir"].value = tuple(active_light_dir)
        prog_3d["u_cam_pos"].value = tuple(cam_pos)
        prog_3d["u_light_pos"].value = tuple(np.asarray(cam_pos, dtype="f4").reshape(3))
        prog_3d["u_point_light"].value = 1.0 if camera_light else 0.0
        prog_3d["u_light_pos"].value = tuple(active_light_pos)

        step = 1.0
        snap_x = math.floor(cam_pos[0] / step) * step
        snap_z = math.floor(cam_pos[2] / step) * step
        grid_model = Matrix44.from_translation([snap_x, 0.0, snap_z], dtype="f4")
        grid_mvp = (proj * view * grid_model).astype("f4")

        prog_3d["u_mvp"].write(grid_mvp.tobytes())
        prog_3d["u_shade_strength"].value = 0.0
        prog_3d["u_color"].value = (0.25, 0.28, 0.34, 1.0)
        grid_vao.render(moderngl.LINES)

        # Restore world MVP for origin axes (if you draw them) and cuboids
        world_mvp = (proj * view * Matrix44.identity(dtype="f4")).astype("f4")
        prog_3d["u_mvp"].write(world_mvp.tobytes())

        # Opaque cuboids first, then transparent cuboids
        for cuboid in opaque_cuboids + transparent_cuboids:
            is_sel = (selected_label is not None) and (getattr(cuboid, "label", None) == selected_label)
            cuboid.draw(proj, view, model=cuboid.model, is_selected=is_sel)

        # 5. Pass 3: 2D HUD Overlay
        hud_surface.fill((0, 0, 0, 0))
        pygame.draw.rect(hud_surface, (255, 255, 255), ((0, 0), (WIDTH, 40)), 0)
        pygame.draw.rect(hud_surface, (0, 0, 0), ((0, 0), (WIDTH, 40)), 2)
        info = (
            f"Pos: ({cam_pos[0]:.2f}, {cam_pos[1]:.2f}, {cam_pos[2]:.2f})  "
            f"Yaw: {math.degrees(yaw):.1f} deg  Pitch: {math.degrees(pitch):.1f} deg  "
            f"Light: {'Camera' if camera_light else 'World'}  "
            f"selected: {selected_label}"
        )
        hud_surface.blit(font.render(info, True, (0, 0, 0)), (16, 12))

        if selected_label is not None and selected_anchor_world is not None:
            label_pos = world_to_screen(selected_anchor_world, view, proj, WIDTH, HEIGHT)
            if label_pos is not None:
                lx, ly = int(label_pos[0]), int(label_pos[1])
                text_surf = font.render(str(selected_label), True, (255, 255, 0), (20, 20, 25))
                hud_surface.blit(text_surf, (lx, ly))

        flipped = pygame.transform.flip(hud_surface, False, True)
        hud_tex.write(pygame.image.tobytes(flipped, "RGBA"))

        ctx.disable(moderngl.DEPTH_TEST)
        hud_tex.use(location=0)
        prog_2d["u_tex"].value = 0
        quad_vao.render(moderngl.TRIANGLES)

        pygame.display.flip()