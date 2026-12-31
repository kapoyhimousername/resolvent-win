#version 440
// A floating pane of glass. "source" is a blurred picture of what lies under the pane, with a margin of "pad" on each side.
// The edge bends that picture and splits its colors a little, the middle carries the tint that keeps the text readable.
layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;
layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    vec2 size;
    vec4 tint;
    float radius;
    float pad;
    float depth;    // width of the bent edge
    float dark;
    float cover;    // how much of the tint covers the picture
};
layout(binding = 1) uniform sampler2D source;
float box(vec2 p) {
    vec2 q = abs(p - size * 0.5) - size * 0.5 + radius;
    return min(max(q.x, q.y), 0.0) + length(max(q, 0.0)) - radius;
}
// Outside of the source there is no picture. The tint fills that part, or a dark edge would show.
vec3 under(vec2 p) { vec4 c = texture(source, (p + pad) / (size + 2.0 * pad)); return c.rgb + tint.rgb * (1.0 - c.a); }
void main() {
    vec2 p = qt_TexCoord0 * size;
    float d = box(p), mask = clamp(0.5 - d, 0.0, 1.0);
    if (mask <= 0.0) { fragColor = vec4(0.0); return; }
    vec2 n = normalize(vec2(box(p + vec2(0.7, 0.0)) - box(p - vec2(0.7, 0.0)), box(p + vec2(0.0, 0.7)) - box(p - vec2(0.0, 0.7))) + vec2(1e-5));
    float t = clamp(1.0 + d / depth, 0.0, 1.0), bend = (1.0 - sqrt(1.0 - t * t)) * depth * 1.7;
    vec3 c = vec3(under(p - n * bend * 0.9).r, under(p - n * bend).g, under(p - n * bend * 1.1).b);
    float grey = dot(c, vec3(0.3, 0.59, 0.11));
    c = clamp(mix(vec3(grey), c, 1.35), 0.0, 1.0);
    c = mix(c, tint.rgb, cover * (1.0 - 0.35 * t * t));
    float top = max(dot(n, vec2(-0.35, -0.94)), 0.0), low = max(dot(n, vec2(0.35, 0.94)), 0.0);
    float rim = exp(-pow((-d - 1.0) / 1.1, 2.0));
    c += vec3(rim * (0.10 + 0.42 * top + 0.18 * low) * mix(0.9, 0.7, dark) + t * t * 0.05);
    c -= vec3(rim * (1.0 - dark) * low * 0.10);
    fragColor = vec4(clamp(c, 0.0, 1.0), 1.0) * mask * qt_Opacity;
}
