import pygame
import sys
import array
#from OpenGL.GL import *
#from OpenGL.GLU import *
#import struct
import moderngl

# Create a standalone headless context to check OpenGL support
ctx = moderngl.create_context(standalone=True)

print("OpenGL Version:", ctx.version_code)
print("GPU Vendor:", ctx.info["GL_VENDOR"])
print("GPU Renderer:", ctx.info["GL_RENDERER"])

pygame.init()
screen = pygame.display.set_mode((800, 600), pygame.OPENGL | pygame.DOUBLEBUF)
display = pygame.Surface((800, 600))
ctx = moderngl.create_context()
clock = pygame.time.Clock()
image = pygame.image.load("image.jpg")

quad_buffer = ctx.buffer(data=array.array('f', [
    #position (x, y) uv coords (x, y)
    -1.0, 1.0, 0.0, 0.0, #top left
    1.0, 1.0, 1.0, 0.0, #top right
    -1.0, -1.0, 0.0, 1.0, #bottom left
    1.0, -1.0, 1.0, 1.0 #bottom right
]))

vert_shader = """
#version 330 core

in vec2 vert;
in vec2 texcoord;
out vec2 uvs;

void main() {
    uvs = texcoord;
    gl_position = vec4(vert, 0.0, 1.0);
}
"""

frag_shader = """
#version 330 core

uniform sampler2D tex;

in vec2 uvs;
out vec4 f_color;

void main() {
    f_color = vec4(texture(tex, uvs).rgb, 1.0);
}
"""

program = ctx.program(vertex_shader=vert_shader, fragment_shader=frag_shader)
render_object = ctx.vertex_array(program, [(quad_buffer, "2f 2f", "vert", "texcoord")])

def surf_to_texture(surf):
    tex = ctx.texture(surf.get_size(), 4)
    tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
    tex.swizzle = "BGRA"
    tex.write(surf.get_view("1"))
    return tex

while True:
    display.fill((0, 0, 0))
    display.blit(image, pygame.mouse.get_pos())

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            pygame.quit()
            sys.exit()

    frame_tex = surf_to_texture(display)
    frame_tex.use(0)
    program["tex"] = 0
    render_object.render(mode=moderngl.TRIANGLE_STRIP)

    pygame.display.flip()

    frame_tex.release()

    clock.tick(60)