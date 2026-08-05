// Teaching-sample renderer for the "Kuji-In" challenge.
//
// Adapted from gen_samples.cpp of thebabush/llvm-jutsu (MIT). Changes from upstream:
//   * the value list is the four *known* reference values handed to players -- never
//     a flag chunk;
//   * each value is also written flattened onto white, because the raw renders have a
//     transparent background and dark-mode image viewers show black-on-black.
//
// No LLVM involved here: this is a plain compile against the same hand_png_helper.cpp
// the binary uses at runtime, so the samples are pixel-identical to what the pass emits.
#include "lodepng.h"
#include <cstdint>
#include <cstdio>
#include <vector>

// Declare the render function from hand_png_helper.cpp
namespace {
std::vector<uint8_t> render_i32_png(uint32_t value);
}

// Include the implementation directly to access the render function
#include "hand_png_helper.cpp"

namespace {

// Decode a rendered PNG, composite it over opaque white, re-encode.
std::vector<uint8_t> flatten_on_white(const std::vector<uint8_t> &png) {
    std::vector<uint8_t> px;
    unsigned w = 0, h = 0;
    if (lodepng::decode(px, w, h, png, LCT_RGBA, 8) != 0) return {};

    for (size_t i = 0; i < px.size(); i += 4) {
        float a = px[i + 3] / 255.0f;
        for (int c = 0; c < 3; c++)
            px[i + c] = (uint8_t)(px[i + c] * a + 255.0f * (1.0f - a));
        px[i + 3] = 255;
    }

    std::vector<uint8_t> out;
    lodepng::encode(out, px, w, h, LCT_RGBA, 8);
    return out;
}

} // namespace

int main(int argc, char **argv) {
    // Single-shot mode: `gen_samples <hexvalue> <out.png>` -- used when regenerating a
    // one-off reference render by hand. Default mode writes the player-facing set.
    if (argc == 3) {
        uint32_t val = (uint32_t)strtoul(argv[1], nullptr, 16);
        std::vector<uint8_t> png = render_i32_png(val);
        lodepng::save_file(png, argv[2]);
        printf("Rendered %08X -> %s (%zu bytes)\n", val, argv[2], png.size());
        return 0;
    }

    uint32_t values[] = {
        0x00000000,
        0xFFFFFFFF,
        0x44434241,  // "ABCD" in memory order -- teaches the 2x2 grid order
        0x01234567,
    };

    for (uint32_t val : values) {
        std::vector<uint8_t> png = render_i32_png(val);
        char filename[64];
        snprintf(filename, sizeof(filename), "png/sample_%08X.png", val);
        lodepng::save_file(png, filename);
        printf("Generated %s (%zu bytes)\n", filename, png.size());

        std::vector<uint8_t> white = flatten_on_white(png);
        if (white.empty()) {
            fprintf(stderr, "failed to flatten %08X\n", val);
            return 1;
        }
        snprintf(filename, sizeof(filename), "png/sample_%08X_white.png", val);
        lodepng::save_file(white, filename);
        printf("Generated %s (%zu bytes)\n", filename, white.size());
    }

    return 0;
}
