/*
 * Part of 3ds_video.c. The voxel world's picture: diorama, bloom, gloom,
 * Flash's light, the 2D field over it in a swoop, and RenderVoxel.
 */

/* Seals a command list. Before the GPU is started early it is submitted at
 * FrameEnd, whose linear-heap flush covers all producers, Citro2D included;
 * after, the GX wrappers flush before it is queued. */
static void GpuSplit(void)
{
    C3D_FrameSplit(0);
}

/* A second 512x256 colour surface borrows the voxel world's depth buffer.
 * The render target never owns that depth, and both targets are the same size.
 * Allocate and release only outside a frame; give atlas pages priority. */
static void DofRelease(void)
{
    if (sDof) { ClearWhenMadeForget(sDof); C3D_RenderTargetDelete(sDof); }
    sDof = NULL;
    if (sDofTex.data) C3D_TexDelete(&sDofTex);
    memset(&sDofTex, 0, sizeof(sDofTex));
}

static void DofManage(void)
{
    bool wanted = sDofWanted && CtrSettings_VoxelBlur() && !sTransitionRequested;
    sDofWanted = false;
    if (sDof && (sVramAsked || !wanted || sStats.frames - sDofUsedFrame > 60))
    {
        DofRelease();
        sDofRetryFrame = sStats.frames + 120;
    }
    if (!sDof && wanted && !sVramAsked && sStats.frames >= sDofRetryFrame)
    {
        bool allocated = C3D_TexInitVRAM(&sDofTex, 512, 256, GPU_RGB565);
        /* Back on the voxel field, a menu or stage can leave unused surfaces
         * in scattered VRAM for several seconds. Reclaim only surfaces the
         * last frame did not need, then retry once; never evict a visible
         * atlas, stereo target, active menu or battle to make room for blur. */
        if (!allocated && CtrGame_IsOverworld() && !sStageRequested && !sBattleRequested
            && sCentredRequested == CTR_CENTRED_NONE)
        {
            bool freed;

            DofRelease();
            freed = ReleaseIdleLayers();
            freed = ReleaseIdleSurfaces() || freed;
            if (freed)
                allocated = C3D_TexInitVRAM(&sDofTex, 512, 256, GPU_RGB565);
        }
        if (allocated)
        {
            C3D_TexSetFilter(&sDofTex, GPU_NEAREST, GPU_NEAREST);
            C3D_TexSetWrap(&sDofTex, GPU_CLAMP_TO_EDGE, GPU_CLAMP_TO_EDGE);
            sDof = C3D_RenderTargetCreateFromTex(&sDofTex, GPU_TEXFACE_2D, 0, -1);
            if (sDof)
            {
                C3D_FrameBufDepth(&sDof->frameBuf, sLogical->frameBuf.depthBuf, GPU_RB_DEPTH16);
                CtrLog_Write(CTR_LOG_VIDEO, "depth of field surface ready (VRAM free=%lu)",
                             (unsigned long)vramSpaceFree());
            }
        }
        if (!sDof)
        {
            DofRelease();
            sDofRetryFrame = sStats.frames + 120;
            CtrLog_Write(CTR_LOG_VIDEO, "depth of field surface unavailable; retrying later");
        }
    }
}

/* The world uses reversed PICA depth, with near=1 and far=200. Citro2D's
 * orthographic z is [-1,1] and maps to [0,1] in that same depth buffer. */
static float DofQuadDepth(float distance)
{
    const float near = 1.0f, far = 200.0f;
    float d = fmaxf(near, fminf(distance, far));
    float depth = (far / d - 1.0f) * near / (far - near);
    return 2.0f * depth - 1.0f;
}

/* The nearest blur band uses a full-resolution bilinear tap; the outer
 * bands can sample the quarter-size world prepared once for this eye. */
static void DofLayer(float distance, GPU_TESTFUNC compare, float strength, bool positive, bool coarse)
{
    /* Cover the screen while staying inside the picture, not the padded
     * 512x256 texture. Shrinking the sampled extent by one texel puts every
     * bilinear lookup between the first and last valid texel centers. */
    float sx = positive ? 1.0f - 0.5f / CTR_GAME_WIDTH : 0.5f / CTR_GAME_WIDTH;
    float sy = positive ? 1.0f - 0.5f / CTR_GAME_HEIGHT : 0.5f / CTR_GAME_HEIGHT;
    const Tex3DS_SubTexture region = {CTR_GAME_WIDTH, CTR_GAME_HEIGHT,
        sx / 512.0f, 1.0f - sy / 256.0f,
        (CTR_GAME_WIDTH - 1.0f + sx) / 512.0f,
        1.0f - (CTR_GAME_HEIGHT - 1.0f + sy) / 256.0f};
    /* The 100x60 image occupies the upper-left of a 128x64 texture. Its
     * edge texel centers keep interpolation away from unused padding. */
    const Tex3DS_SubTexture small = {CTR_GAME_WIDTH, CTR_GAME_HEIGHT,
        0.5f / 128.0f, 1.0f - 0.5f / 64.0f,
        (CTR_GAME_WIDTH / 4.0f - 0.5f) / 128.0f,
        1.0f - (CTR_GAME_HEIGHT / 4.0f - 0.5f) / 64.0f};
    C2D_ImageTint tint;
    C3D_Tex *source = coarse ? &sBloomTex : &sSurface;
    float z = DofQuadDepth(distance);
    float a = strength * 0.90f;

    C3D_DepthTest(true, compare, GPU_WRITE_COLOR);
    /* One draw has the combined opacity of two stronger blends. */
    C2D_AlphaImageTint(&tint, 1.0f - (1.0f - a) * (1.0f - a));
    C2D_DrawImageAt((C2D_Image){source, coarse ? &small : &region}, 0, 0, z, &tint, 1, 1);
    C2D_Flush(); /* complete this depth comparison before changing it */
}

/* Temporarily reuse bloom's quarter-size surface; bloom is prepared only
 * after depth of field completes, so it can safely overwrite this image. */
static void DofPrepareSmall(void)
{
    const Tex3DS_SubTexture logical = {CTR_GAME_WIDTH, CTR_GAME_HEIGHT, 0, 1,
        CTR_GAME_WIDTH / 512.0f, 1 - CTR_GAME_HEIGHT / 256.0f};

    C2D_TargetClear(sBloom, C2D_Color32(0, 0, 0, 255));
    SceneOn(sBloom);
    C2D_ViewReset();
    SurfaceFilter(GPU_LINEAR);
    C3D_DepthTest(false, GPU_ALWAYS, GPU_WRITE_COLOR);
    C3D_AlphaTest(false, GPU_ALWAYS, 0);
    C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_ONE, GPU_ZERO, GPU_ONE, GPU_ZERO);
    C2D_DrawImageAt((C2D_Image){&sSurface, &logical}, 0, 0, 0, NULL, 0.25f, 0.25f);
    C2D_Flush();
    BlendForget();
}

/* Focus at the current camera aim, not a screen-space strip. Each eye gets
 * its own scene and depth buffer. Three steps on each side retain a gradual
 * falloff while reducing the number of full-screen depth-tested passes. The
 * outer bands use the smaller image when available for a wider blur; the far
 * side uses GREATER because the world uses reversed depth.
 * UI and weather are composed later and stay crisp. */
static C3D_Tex *VoxelDepthOfField(void)
{
    const Tex3DS_SubTexture logical = {CTR_GAME_WIDTH, CTR_GAME_HEIGHT, 0, 1,
        CTR_GAME_WIDTH / 512.0f, 1 - CTR_GAME_HEIGHT / 256.0f};
    float strength = CtrSettings_VoxelBlurStrength() / 100.0f * (1.0f - CtrVoxel_SwoopNeutral());
    float focus = CtrVoxel_FocusDistance();
    if (strength <= 0.005f) return &sSurface;
    sDofWanted = true;
    if (!sDof) return &sSurface;
    sDofUsedFrame = sStats.frames;
    if (sBloom) DofPrepareSmall();
    ColourClear(sDof, 0);
    SceneOn(sDof);
    C2D_ViewReset();
    C3D_DepthTest(false, GPU_ALWAYS, GPU_WRITE_COLOR);
    Blend(5, false, false);
    C2D_DrawImageAt((C2D_Image){&sSurface, &logical}, 0, 0, 0, NULL, 1, 1);
    C2D_Flush();
    SurfaceFilter(GPU_LINEAR);
    DofLayer(focus * 1.10f, GPU_GREATER, strength * 0.22f, true, false);
    DofLayer(focus * 1.38f, GPU_GREATER, strength * 0.48f, false, sBloom != NULL);
    DofLayer(focus * 1.70f, GPU_GREATER, strength * 0.70f, true, sBloom != NULL);
    DofLayer(focus * 0.90f, GPU_LESS, strength * 0.22f, true, false);
    DofLayer(focus * 0.68f, GPU_LESS, strength * 0.48f, false, sBloom != NULL);
    DofLayer(focus * 0.50f, GPU_LESS, strength * 0.70f, true, sBloom != NULL);
    SurfaceFilter(GPU_NEAREST);
    C3D_DepthTest(false, GPU_ALWAYS, GPU_WRITE_COLOR);
    BlendForget();
    return &sDofTex;
}

/*
 * Bloom: the brightest parts of the picture - sunlit sand, white walls, water
 * catching the light - glow softly into their surroundings. The world surface
 * is drawn at a quarter of its size into a small target, keeping only what is
 * brighter than BLOOM_THRESHOLD (texture environment 4, which citro2d leaves
 * free), then stretched back over the screen with bilinear filtering and
 * added. Two passes: 6000 pixels, then one additive screen.
 */
#define BLOOM_W (CTR_GAME_WIDTH / 4)
#define BLOOM_H (CTR_GAME_HEIGHT / 4)
#define BLOOM_THRESHOLD 0.85f

static void VoxelBloomPrepare(void)
{
    const Tex3DS_SubTexture logical = {CTR_GAME_WIDTH, CTR_GAME_HEIGHT, 0, 1,
        CTR_GAME_WIDTH / 512.0f, 1 - CTR_GAME_HEIGHT / 256.0f};
    unsigned t = (unsigned)(BLOOM_THRESHOLD * 255.0f + 0.5f);
    C3D_TexEnv *env;

    C2D_TargetClear(sBloom, C2D_Color32(0, 0, 0, 255));
    SceneOn(sBloom);
    C2D_ViewReset();
    Blend(5, false, false);
    SurfaceFilter(GPU_LINEAR);
    /* Replace, not blend: the surface's alpha is not the picture's. */
    C3D_AlphaTest(false, GPU_ALWAYS, 0);
    C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_ONE, GPU_ZERO, GPU_ONE, GPU_ZERO);
    /* (colour - threshold) x 4: black below it. */
    env = C3D_GetTexEnv(4);
    C3D_TexEnvInit(env);
    C3D_TexEnvSrc(env, C3D_RGB, GPU_PREVIOUS, GPU_CONSTANT, GPU_CONSTANT);
    C3D_TexEnvFunc(env, C3D_RGB, GPU_SUBTRACT);
    C3D_TexEnvScale(env, C3D_RGB, GPU_TEVSCALE_4);
    C3D_TexEnvColor(env, 0xFF000000u | t << 16 | t << 8 | t);
    C2D_DrawImageAt((C2D_Image){&sSurface, &logical}, 0, 0, 0, NULL, 0.25f, 0.25f);
    C2D_Flush();
    C3D_TexEnvInit(C3D_GetTexEnv(4));
    SurfaceFilter(GPU_NEAREST);
    BlendForget();
}

static void VoxelBloomCompose(float strength)
{
    const Tex3DS_SubTexture region = {BLOOM_W, BLOOM_H, 0, 1,
        BLOOM_W / 128.0f, 1 - BLOOM_H / 64.0f};
    C2D_ImageTint tint;

    C2D_Flush();
    C3D_AlphaTest(false, GPU_ALWAYS, 0);
    C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_SRC_ALPHA, GPU_ONE, GPU_ZERO, GPU_ONE);
    C2D_AlphaImageTint(&tint, strength);
    C2D_DrawImageAt((C2D_Image){&sBloomTex, &region}, 0, 0, 0, &tint, 4.0f, 4.0f);
    C2D_Flush();
    BlendForget();
}

/*
 * The game's own UI and weather over the voxel world. BG0 carries text; only
 * OAM entries tagged by the sprite sorter as weather are composed. Drawing all
 * OBJ here would duplicate the player and every NPC over their billboards.
 */

/*
 * The dark of a cave: a soft ring of shadow closing in round the player, over
 * the world and under the game's text. One textured quad (CtrVoxel_Gloom).
 */
static void VoxelGloom(void)
{
    float x, y, size, amount;
    const C3D_Tex *tex = CtrVoxel_Gloom(&x, &y, &size, &amount);
    C2D_ImageTint tint;

    if (tex == NULL || amount <= 0.0f) return;
    const Tex3DS_SubTexture whole = {tex->width, tex->height, 0.0f, 1.0f, 1.0f, 0.0f};
    unsigned alpha = (unsigned)(amount * 255.0f + 0.5f);

    Blend(5, false, false);
    C2D_PlainImageTint(&tint, C2D_Color32(0, 0, 0, alpha > 255 ? 255 : alpha), 1.0f);
    C2D_DrawImageAt((C2D_Image){(C3D_Tex *)tex, &whole}, x - size * 0.5f, y - size * 0.5f, 0,
                    &tint, size / tex->width, size / tex->height);
    C2D_Flush();
    BlendForget();
}

/*
 * A cave's veil (CtrVoxel_CaveVeil): the picture dimmed gently towards the
 * edges round the player and a faint warm light added round them, in one
 * premultiplied quad laid with (ONE, ONE - source alpha); its colour scaled
 * by amount x light through the tint's blend towards black, its alpha by
 * amount. Where the quad does not reach (the player far off the middle) the
 * rest is filled with its rim. Not alpha tested: the warm light is colour
 * where alpha is 0. The destination's alpha is left as it is.
 */
static void VoxelCaveVeil(void)
{
    CtrVoxelCaveVeil veil;
    C2D_ImageTint tint;
    float x0, y0, x1, y1;
    unsigned alpha;
    uint32_t rim;

    if (!CtrVoxel_CaveVeil(&veil)) return;
    const Tex3DS_SubTexture whole = {veil.tex->width, veil.tex->height, 0.0f, 1.0f, 1.0f, 0.0f};
    alpha = (unsigned)(veil.amount * 255.0f + 0.5f);
    rim = C2D_Color32((uint8_t)(veil.rim[0] * veil.amount * 255.0f + 0.5f),
                      (uint8_t)(veil.rim[1] * veil.amount * 255.0f + 0.5f),
                      (uint8_t)(veil.rim[2] * veil.amount * 255.0f + 0.5f),
                      (uint8_t)(veil.rimAlpha * veil.amount * 255.0f + 0.5f));
    x0 = veil.x - veil.halfW; x1 = veil.x + veil.halfW;
    y0 = veil.y - veil.halfH; y1 = veil.y + veil.halfH;

    C2D_Flush();
    Blend(5, false, false);
    C3D_AlphaTest(false, GPU_ALWAYS, 0);
    C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_ONE, GPU_ONE_MINUS_SRC_ALPHA, GPU_ZERO, GPU_ONE);
    C2D_PlainImageTint(&tint, C2D_Color32(0, 0, 0, alpha > 255 ? 255 : alpha),
                       1.0f - veil.amount * veil.light);
    C2D_DrawImageAt((C2D_Image){(C3D_Tex *)veil.tex, &whole}, x0, y0, 0, &tint,
                    2.0f * veil.halfW / veil.tex->width, 2.0f * veil.halfH / veil.tex->height);
    if (y0 > 0.0f) C2D_DrawRectSolid(0, 0, 0, CTR_GAME_WIDTH, y0, rim);
    if (y1 < CTR_GAME_HEIGHT) C2D_DrawRectSolid(0, y1, 0, CTR_GAME_WIDTH, CTR_GAME_HEIGHT - y1, rim);
    if (x0 > 0.0f) C2D_DrawRectSolid(0, y0, 0, x0, y1 - y0, rim);
    if (x1 < CTR_GAME_WIDTH) C2D_DrawRectSolid(x1, y0, 0, CTR_GAME_WIDTH - x1, y1 - y0, rim);
    C2D_Flush();
    BlendForget();
}

/* A warm film-like leak on the edge of the drought image. Reuses the cave
 * vignette's feathered mask, shares timing across eyes and stays under UI. */
static void VoxelFilmBurn(void)
{
    float x, y, size, amount;
    const C3D_Tex *tex = CtrVoxel_FilmBurn(&x, &y, &size, &amount);
    C2D_ImageTint tint;
    if (tex == NULL || amount <= 0.0f)
        return;
    const Tex3DS_SubTexture whole = {tex->width, tex->height, 0.0f, 1.0f, 1.0f, 0.0f};
    unsigned alpha = (unsigned)(amount * 255.0f + 0.5f);

    C2D_Flush();
    C3D_AlphaTest(false, GPU_ALWAYS, 0);
    C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_SRC_ALPHA, GPU_ONE, GPU_ZERO, GPU_ONE);
    C2D_PlainImageTint(&tint, C2D_Color32(255, 96, 28, alpha > 255 ? 255 : alpha), 1.0f);
    C2D_DrawImageAt((C2D_Image){(C3D_Tex *)tex, &whole}, x - size * 0.5f, y - size * 0.5f, 0,
                    &tint, size / tex->width, size / tex->height);
    C2D_Flush();
    BlendForget();
}

/* A faint, slowly moving water grain over the world, before any UI. One
 * repeat-wrapped texture quad; the supplied offsets are the same in both eyes. */
static void VoxelWaterNoise(void)
{
    float u, v, amount;
    const C3D_Tex *tex = CtrVoxel_WaterNoise(&u, &v, &amount);
    C2D_ImageTint tint;
    if (tex == NULL || amount <= 0.0f)
        return;
    const float scale = 2.0f; /* grain texel in logical pixels */
    const Tex3DS_SubTexture surface = {
        CTR_GAME_WIDTH, CTR_GAME_HEIGHT, u, v + CTR_GAME_HEIGHT / (scale * tex->height),
        u + CTR_GAME_WIDTH / (scale * tex->width), v
    };
    unsigned alpha = (unsigned)(amount * 255.0f + 0.5f);

    Blend(5, false, false);
    C2D_PlainImageTint(&tint, C2D_Color32(145, 211, 225, alpha > 255 ? 255 : alpha), 1.0f);
    C2D_DrawImageAt((C2D_Image){(C3D_Tex *)tex, &surface}, 0, 0, 0, &tint, 1.0f, 1.0f);
    C2D_Flush();
    BlendForget();
}

/*
 * Cave light in the voxel world. A wide, gradual feather keeps the game's
 * radius as approximately the half-dark point. Before Flash a narrow beam
 * follows the player's facing; as the game's radius opens, it becomes a
 * warmer lantern. Both eyes share the same changing mask. The two textures
 * and dark rectangles are faded under the UI.
 */
#define FLASH_LIGHT_DIM 64
#define FLASH_LIGHT_QUAD VOXEL_FLASH_QUAD
static C3D_Tex sFlashDarkTex, sFlashPoolTex;
static bool sFlashTexTried, sFlashTexReady;
static uint8_t sFlashLanternDark[FLASH_LIGHT_DIM * FLASH_LIGHT_DIM];
static uint8_t sFlashLanternPool[FLASH_LIGHT_DIM * FLASH_LIGHT_DIM];
static int sFlashMaskDirection = -1, sFlashMaskMix = -1;
static uint32_t sFlashMaskFrame;
static bool sFlashMaskFrameValid;

static void MakeFlashLight(void)
{
    uint32_t *dark;
    uint8_t *pool;

    sFlashTexTried = true;
    if (!C3D_TexInit(&sFlashDarkTex, FLASH_LIGHT_DIM, FLASH_LIGHT_DIM, GPU_RGBA8))
        goto fail;
    if (!C3D_TexInit(&sFlashPoolTex, FLASH_LIGHT_DIM, FLASH_LIGHT_DIM, GPU_A8))
    {
        C3D_TexDelete(&sFlashDarkTex);
        goto fail;
    }
    dark = sFlashDarkTex.data;
    pool = sFlashPoolTex.data;
    for (unsigned y = 0; y < FLASH_LIGHT_DIM; ++y)
        for (unsigned x = 0; x < FLASH_LIGHT_DIM; ++x)
        {
            float dx = ((float)x + 0.5f) / (FLASH_LIGHT_DIM * 0.5f) - 1.0f;
            float dy = ((float)y + 0.5f) / (FLASH_LIGHT_DIM * 0.5f) - 1.0f;
            float d = sqrtf(dx * dx + dy * dy) * FLASH_LIGHT_QUAD;
            VoxelFlashSample sample = VoxelFlash_Sample(d);
            unsigned texel = CtrVideo_Texel(x, y, FLASH_LIGHT_DIM), a;

            a = (unsigned)(sample.dark * 255.0f + 0.5f);
            sFlashLanternDark[texel] = a;
            sFlashLanternPool[texel] = (uint8_t)(sample.pool * 255.0f + 0.5f);
            dark[texel] = (uint32_t)(sample.amber * 255.0f) << 24
                        | (uint32_t)(sample.amber * 150.0f) << 16
                        | (uint32_t)(sample.amber * 60.0f) << 8 | a;
            pool[texel] = sFlashLanternPool[texel];
        }
    C3D_TexSetFilter(&sFlashDarkTex, GPU_LINEAR, GPU_LINEAR);
    C3D_TexSetWrap(&sFlashDarkTex, GPU_CLAMP_TO_EDGE, GPU_CLAMP_TO_EDGE);
    TexFilled(&sFlashDarkTex);
    C3D_TexSetFilter(&sFlashPoolTex, GPU_LINEAR, GPU_LINEAR);
    C3D_TexSetWrap(&sFlashPoolTex, GPU_CLAMP_TO_EDGE, GPU_CLAMP_TO_EDGE);
    TexFilled(&sFlashPoolTex);
    sFlashTexReady = true;
    return;
fail:
    CtrLog_Write(CTR_LOG_VIDEO, "flash light textures not made (linear free=%lu)",
                 (unsigned long)linearSpaceFree());
}

/* Update only after a quantized direction or Flash state changes, and only
 * once per frame: the GPU can still be drawing the first eye when the second
 * is composed. The lantern samples were made once above, so turning a beam
 * needs no per-texel square roots or additional screen-sized rendering. */
static void UpdateFlashMask(float forwardX, float forwardY, float sx, float sy, float lantern)
{
    const float pi = 3.14159265359f, tau = 6.28318530718f;
    uint32_t *dark = sFlashDarkTex.data;
    uint8_t *pool = sFlashPoolTex.data;
    int mix = (int)(VoxelFlash_Unit(lantern) * 32.0f + 0.5f);
    int direction;
    float fx, fy, amount = mix / 32.0f;

    if (sFlashMaskFrameValid && sFlashMaskFrame == sStats.frames) return;
    sFlashMaskFrame = sStats.frames;
    sFlashMaskFrameValid = true;
    if (mix == 32)
        direction = 0; /* the centered lantern does not rotate */
    else if (sx > 0.01f && sy > 0.01f && (fabsf(forwardX) + fabsf(forwardY)) > 0.01f)
        direction = ((int)floorf((atan2f(forwardY / sy, forwardX / sx) + pi)
                               * (64.0f / tau) + 0.5f)) & 63;
    else
        direction = sFlashMaskDirection >= 0 ? sFlashMaskDirection : 16;
    if (direction == sFlashMaskDirection && mix == sFlashMaskMix) return;
    sFlashMaskDirection = direction;
    sFlashMaskMix = mix;
    fx = cosf(direction * (tau / 64.0f) - pi);
    fy = sinf(direction * (tau / 64.0f) - pi);

    for (unsigned y = 0; y < FLASH_LIGHT_DIM; ++y)
        for (unsigned x = 0; x < FLASH_LIGHT_DIM; ++x)
        {
            float dx = (((float)x + 0.5f) / (FLASH_LIGHT_DIM * 0.5f) - 1.0f) * FLASH_LIGHT_QUAD;
            float dy = (((float)y + 0.5f) / (FLASH_LIGHT_DIM * 0.5f) - 1.0f) * FLASH_LIGHT_QUAD;
            VoxelFlashSample beam = VoxelFlash_Beam(dx * fx + dy * fy, -dx * fy + dy * fx);
            unsigned texel = CtrVideo_Texel(x, y, FLASH_LIGHT_DIM);
            float alpha = beam.dark * (1.0f - amount) + (sFlashLanternDark[texel] / 255.0f) * amount;
            float amber = beam.amber * (1.0f - amount) + 0.20f * (1.0f - sFlashLanternDark[texel] / 255.0f) * amount;
            float glow = beam.pool * (1.0f - amount) + (sFlashLanternPool[texel] / 255.0f) * amount;
            dark[texel] = (uint32_t)(amber * 255.0f) << 24 | (uint32_t)(amber * 150.0f) << 16
                        | (uint32_t)(amber * 60.0f) << 8 | (unsigned)(alpha * 255.0f + 0.5f);
            pool[texel] = (uint8_t)(glow * 255.0f + 0.5f);
        }
    C3D_TexFlush(&sFlashDarkTex);
    C3D_TexFlush(&sFlashPoolTex);
}

static void VoxelFlashLight(void)
{
    const Tex3DS_SubTexture whole = {FLASH_LIGHT_DIM, FLASH_LIGHT_DIM, 0.0f, 1.0f, 1.0f, 0.0f};
    float x = CTR_GAME_WIDTH * 0.5f, y = CTR_GAME_HEIGHT * 0.5f, sx = 1.0f, sy = 1.0f;
    float forwardX = 0.0f, forwardY = 0.0f;
    float t = (float)sFieldLight.ticks, radius, w, h, x0, y0, x1, y1, fade = sPaletteFade;
    float lantern = VoxelFlash_LanternMix(sFieldLight.shown);
    uint32_t fadeTo = CtrVideo_RGBA8(sPaletteFadeColor, true);
    uint32_t dark = C2D_Color32((uint8_t)((fadeTo >> 24) * fade), (uint8_t)(((fadeTo >> 16) & 255) * fade),
                                (uint8_t)(((fadeTo >> 8) & 255) * fade), 255);
    C2D_ImageTint tint;

    if (!FieldLightShown()) return;
    if (!sFlashTexTried) MakeFlashLight();
    CtrVoxel_PlayerLightSpot(&x, &y, &sx, &sy, &forwardX, &forwardY);
    if (sFlashTexReady) UpdateFlashMask(forwardX, forwardY, sx, sy, lantern);
    /* Nearly steady as a flashlight, a subtle breath as a lantern. */
    radius = VoxelFlash_VisualRadius(sFieldLight.shown)
           * (1.0f + (0.002f + 0.005f * lantern) * sinf(t * 0.071f));
    /* An authored shot may widen the visual pool without changing the
     * underlying puzzle's flash level or the normal gameplay view. */
    float shotRadius = CtrVoxel_CinematicLightRadius();
    if (shotRadius > radius) radius = shotRadius;
    w = radius * FLASH_LIGHT_QUAD * sx;
    h = radius * FLASH_LIGHT_QUAD * sy;
    x0 = x - w; x1 = x + w;
    y0 = y - h; y1 = y + h;

    C2D_Flush();
    Blend(5, false, false);
    if (sFlashTexReady && radius > 0.5f)
    {
        float glow = (0.055f + 0.025f * lantern + 0.008f * lantern * sinf(t * 0.21f)
                    + 0.55f * sFieldLight.burst) * (1.0f - fade);

        if (glow > 0.004f)
        {
            unsigned a = (unsigned)(glow * 255.0f + 0.5f);

            C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_SRC_ALPHA, GPU_ONE, GPU_ZERO, GPU_ONE);
            C2D_PlainImageTint(&tint, C2D_Color32(255, (uint8_t)(244.0f - 21.0f * lantern),
                                                   (uint8_t)(224.0f - 44.0f * lantern),
                                                   a > 255 ? 255 : a), 1.0f);
            C2D_DrawImageAt((C2D_Image){&sFlashPoolTex, &whole}, x0, y0, 0, &tint,
                            2.0f * w / FLASH_LIGHT_DIM, 2.0f * h / FLASH_LIGHT_DIM);
            C2D_Flush();
            C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_SRC_ALPHA, GPU_ONE_MINUS_SRC_ALPHA, GPU_ONE, GPU_ZERO);
        }
        C2D_PlainImageTint(&tint, dark, fade);
        C2D_DrawImageAt((C2D_Image){&sFlashDarkTex, &whole}, x0, y0, 0, &tint,
                        2.0f * w / FLASH_LIGHT_DIM, 2.0f * h / FLASH_LIGHT_DIM);
    }
    else
        x0 = x1 = x, y0 = y1 = y;
    /* The dark round the quad. */
    if (y0 > 0.0f) C2D_DrawRectSolid(0, 0, 0, CTR_GAME_WIDTH, y0, dark);
    if (y1 < CTR_GAME_HEIGHT) C2D_DrawRectSolid(0, y1, 0, CTR_GAME_WIDTH, CTR_GAME_HEIGHT - y1, dark);
    if (x0 > 0.0f) C2D_DrawRectSolid(0, y0, 0, x0, y1 - y0, dark);
    if (x1 < CTR_GAME_WIDTH) C2D_DrawRectSolid(x1, y0, 0, CTR_GAME_WIDTH - x1, y1 - y0, dark);
    C2D_Flush();
    BlendForget();
}

/* Blend the game's orb colour over the voxel world. The GBA opens WIN0
 * line by line, then keeps the whole field tinted while BLDALPHA fades out.
 * Scale those 240x160 window rows across the actual 400x240 viewport so the
 * world does not end at the old GBA rectangle. */
static void VoxelOrbEffect(void)
{
    unsigned alpha = Reg(0x52);
    unsigned eva = VoxelOrbWeight(alpha & 31);
    unsigned evb = VoxelOrbWeight((alpha >> 8) & 31);
    uint32_t rgba = CtrVideo_RGBA8(sMemory.palette[15 * 16 + 1], true);
    uint32_t colour = C2D_Color32(rgba >> 24, rgba >> 16, rgba >> 8, 255);

    C2D_Flush();
    C2D_ViewReset();
    C3D_AlphaBlend(GPU_BLEND_ADD, GPU_BLEND_ADD, GPU_CONSTANT_COLOR,
                   GPU_CONSTANT_ALPHA, GPU_ONE, GPU_ZERO);
    C3D_BlendingColor(C2D_Color32(eva, eva, eva, evb));
    if (sLineWindows.windows & 1u)
    {
        for (unsigned y = 0, next; y < 160; y = next)
        {
            unsigned across = sLineWindows.across[0][y];
            VoxelOrbBand band;
            for (next = y + 1; next < 160 && sLineWindows.across[0][next] == across; ++next) {}
            if (VoxelOrbWindowBand(across, y, next, CTR_GAME_WIDTH, CTR_GAME_HEIGHT, &band))
                C2D_DrawRectSolid(band.x, band.y, 0, band.width, band.height, colour);
        }
    }
    else
        C2D_DrawRectSolid(0, 0, 0, CTR_GAME_WIDTH, CTR_GAME_HEIGHT, colour);
    C2D_Flush();
    BlendForget();
}

static void ComposeVoxelOverlay(void)
{
    /* The text band and the prompts beside it are moved together, as the GBA
     * lays them out; a move's banner, which wraps over the whole width, and
     * the weather stay on the glass. */
    int eyeShift = sFieldBanner ? 0 : (int)CtrVoxel_OverlayParallax();

    sPriorityMask = SLOTS_ALL;
    sParallax = 0;
    sLayerOrigin = 0.0f;
    sLayerShift = 0.0f;
    sClipX0 = sClipY0 = 0;
    sClipX1 = CTR_GAME_WIDTH;
    sClipY1 = CTR_GAME_HEIGHT;
    /* A pass over all 128 sprites, four priorities each, costs even with
     * none of its sprites up (0.1 ms each in Azahar): only those with some. */
    bool weather = (sVoxelWeatherOam[0] | sVoxelWeatherOam[1] | sVoxelWeatherOam[2] | sVoxelWeatherOam[3]
                    | sFogOam[0] | sFogOam[1] | sFogOam[2] | sFogOam[3]) != 0;
    bool screen = ((sScreenOam[0] & ~sVoxelWeatherOam[0]) | (sScreenOam[1] & ~sVoxelWeatherOam[1])
                   | (sScreenOam[2] & ~sVoxelWeatherOam[2]) | (sScreenOam[3] & ~sVoxelWeatherOam[3])) != 0;

    if (sSwoopFieldObjs)
    {
        /* The object events as the 2D field draws them, under everything
         * else of the overlay (the swoop, with the cards squashed away). */
        sVoxelObjPass = VOXEL_OBJ_FIELD;
        Layers(1u << 4);
        BlendForget();
    }
    sVoxelObjPass = VOXEL_OBJ_WEATHER;
    /* With the blending: clouds and fog are semi-transparent sprites, and
     * drawn without it they hid the world under them. */
    if (weather) Layers(1u << 4 | 32u);
    BlendForget();
    /* Text windows and prompts must stay above the precipitation. */
    sLayerOrigin = (sFieldBanner || WindowLightShown() ? 0.0f : CTR_FIELD_UI_SHIFT) + (float)eyeShift;
    /* With the blending: the orbs' light (DoOrbEffect) is this layer, tinted
     * and laid over the map, and drawn without it the light hid the world.
     * Seen through its window, a circle (WindowLight), and not moved to the
     * text band. */
    if (sOrbEffect)
        VoxelOrbEffect();
    else
        Layers(1u << 0 | 32u);
    sLayerOrigin = 0.0f;
    sOverlayEyeShift = eyeShift;
    sVoxelObjPass = VOXEL_OBJ_SCREEN;
    if (screen) Layers(1u << 4);
    sVoxelObjPass = VOXEL_OBJ_NONE;
    sOverlayEyeShift = 0;
}

/*
 * The world to one screen target: the logical surface cleared and the world
 * drawn into it from `eye` (-1: the middle camera; 0, 1: one eye of the
 * pair), then the picture to the target with its depth of field, glow and the
 * dark of a cave, and the game's text and weather over it. With the slider
 * up this runs once per eye, the logical surface and the bloom's target
 * reused in turn: the GPU takes the frame's commands in order, so the second
 * eye's clear comes after the first eye's picture has been copied out. What
 * is laid over the world is placed as that eye saw it (CtrVoxel_Draw sets
 * the eye the voxel module projects by); the weather is the same in both
 * eyes, on the glass, and the text in front of the nearest world
 * (ComposeVoxelOverlay).
 */
static void RenderVoxelTo(C3D_RenderTarget *target, int eye, uint32_t clear, bool first)
{
    const Tex3DS_SubTexture logical = {CTR_GAME_WIDTH, CTR_GAME_HEIGHT, 0, 1,
        CTR_GAME_WIDTH / 512.0f, 1 - CTR_GAME_HEIGHT / 256.0f};
    float bloom;
    C3D_Tex *picture;
    unsigned cut = CtrVoxel_MeasureCut();

    /* C2D_TargetClear clears colour and depth, which the 3D pass needs. */
    C2D_TargetClear(sLogical, clear);
    CtrLog_Mark("present: draw, voxel world");
    CtrVoxel_Draw(sLogical, eye);
    CtrLog_Mark("present: draw, voxel post (blur, glow, veils, overlay)");
    sSceneOn = NULL; /* drawn on with C3D_FrameDrawOn, behind SceneOn's back */

    /* Finish the world before sampling it. UI is drawn on top after blur.
     * The GPU draws it from here while the rest is recorded (GpuStartEarly):
     * until FrameEnd it waited, and every field frame took CPU + GPU, its
     * 6-9 ms of world after the whole present (DROP ... gpu late). The
     * second eye's world is split off the same way, for the same reason. */
    C3D_SetScissor(GPU_SCISSOR_DISABLE, 0, 0, 0, 0);
    if (first)
    {
        sGpuStage = CTR_STAGE_WORLD;
        GpuStartEarly(CTR_EARLY_VOXEL);
    }
    else
    {
        GpuSplit();
        sGpuStage = CTR_STAGE_WORLD;
    }

    /* Back to the 2D compositor, which assumes its own program and no depth. */
    C2D_Prepare();
    C3D_DepthTest(false, GPU_ALWAYS, GPU_WRITE_COLOR);
    BlendForget();
    picture = (CtrSettings_VoxelBlur() && !(cut & CTR_VOXEL_CUT_DIORAMA))
            ? VoxelDepthOfField() : &sSurface;
    bloom = sBloom != NULL && !(cut & CTR_VOXEL_CUT_BLOOM) ? CtrVoxel_Bloom() : 0.0f;
    if (bloom > 0.005f)
        VoxelBloomPrepare();
    C2D_TargetClear(target, C2D_Color32(0, 0, 0, 255));
    SceneOn(target);
    C2D_ViewReset();
    Blend(5, false, false);
    C2D_DrawImageAt((C2D_Image){picture, &logical}, 0, 0, 0, NULL, 1, 1);
    if (bloom > 0.005f)
        VoxelBloomCompose(bloom);
    VoxelFilmBurn();
    VoxelWaterNoise();
    VoxelGloom();
    VoxelCaveVeil();
    VoxelFlashLight();
    if (!(Reg(0) & 128) && !(cut & CTR_VOXEL_CUT_OVERLAY)) ComposeVoxelOverlay();
    float cinema = CtrVoxel_CinemaBars();
    if (cinema > 0.001f)
    {
        Blend(5, false, false);
        uint32_t ink = C2D_Color32(0, 0, 0, (u8)(cinema * 255));
        C2D_DrawRectSolid(0, 0, 0, CTR_GAME_WIDTH, 8, ink);
        C2D_DrawRectSolid(0, CTR_GAME_HEIGHT - 8, 0, CTR_GAME_WIDTH, 8, ink);
    }
    C2D_Flush();
    C3D_SetScissor(GPU_SCISSOR_DISABLE, 0, 0, 0, 0);
    GpuSplit();
    sGpuStage = CTR_STAGE_POST;
}

/*
 * The voxel path of the single Citro3D frame opened by CtrVideo_Present.
 * Same shape as RenderEye: compose the logical surface, split, blit it to the
 * screen. What changes is who composes it. `stereo` is the 3D slider, 0 for
 * one picture; with it up the world is drawn to each eye from its own camera
 * (CtrVoxel_SetStereo was given the slider before the update).
 */
/*
 * The swoop's crossfade (voxel_swoop.c): the 2D field, whole, composed as the
 * battle transition composes it (RenderTransition), laid over the finished
 * voxel picture at `alpha`. The text layer is left out: the voxel overlay
 * has drawn it. Into the logical surface, which the voxel picture has left.
 */
static unsigned DepthPlanes(void);
static unsigned BandMask(unsigned band);
static float BandDepth(unsigned band, unsigned count);

/* The whole logical picture laid over the target, moved by a fraction of a
 * pixel with the linear filter on: one tap of a blur (see DioramaTap). */
static void SwoopBlurTap(float dx, float dy, float alpha)
{
    const Tex3DS_SubTexture region = {CTR_GAME_WIDTH - 2, CTR_GAME_HEIGHT - 2,
        (1.0f + dx) / 512.0f, 1.0f - (1.0f + dy) / 256.0f,
        (1.0f + dx + CTR_GAME_WIDTH - 2) / 512.0f, 1.0f - (1.0f + dy + CTR_GAME_HEIGHT - 2) / 256.0f};
    C2D_ImageTint tint;

    C2D_AlphaImageTint(&tint, alpha);
    C2D_DrawImageAt((C2D_Image){&sSurface, &region}, 1, 1, 0, &tint, 1, 1);
}

/* The logical picture softened over the target: four taps round each pixel
 * at `blur` (0..1) of their full strength. */
static void SwoopBlur(float blur)
{
    float wide = blur > 1.0f ? blur - 1.0f : 0.0f;

    if (blur > 1.0f) blur = 1.0f;
    SurfaceFilter(GPU_LINEAR);
    SwoopBlurTap(0.5f, 0.5f, 0.55f * blur);
    SwoopBlurTap(-0.5f, -0.5f, 0.45f * blur);
    SwoopBlurTap(1.5f, -0.5f, 0.35f * blur);
    SwoopBlurTap(-1.5f, 0.5f, 0.30f * blur);
    /* Past 1: wider taps on top, for a softer picture still. */
    if (wide > 0.0f)
    {
        SwoopBlurTap(2.5f, 1.5f, 0.35f * wide);
        SwoopBlurTap(-2.5f, -1.5f, 0.35f * wide);
        SwoopBlurTap(1.5f, -2.5f, 0.30f * wide);
        SwoopBlurTap(-1.5f, 2.5f, 0.30f * wide);
    }
    SurfaceFilter(GPU_NEAREST);
}

static void Field2DOver(float alpha, float blur, uint32_t clear, C3D_RenderTarget *target, float parallax)
{
    const Tex3DS_SubTexture logical = {CTR_GAME_WIDTH, CTR_GAME_HEIGHT, 0, 1,
        CTR_GAME_WIDTH / 512.0f, 1 - CTR_GAME_HEIGHT / 256.0f};
    C2D_ImageTint tint;

    /* The voxel picture, still in the logical surface, softened in place
     * on the target before the 2D field goes over it. */
    if (blur > 0.005f)
    {
        C2D_Prepare();
        C3D_DepthTest(false, GPU_ALWAYS, GPU_WRITE_COLOR);
        BlendForget();
        SceneOn(target);
        C2D_ViewReset();
        Blend(5, false, false);
        SwoopBlur(blur);
        C2D_Flush();
        C3D_FrameSplit(0);
    }

    /* The eye's parallax, as the field's depth planes give its layers
     * (DepthPlanes, BlitBands: the planes it would cut, the furthest at the
     * screen and the rest forward by whole pixels, the backgrounds scrolled
     * together on one plane): composed flat, every layer jumped by it on
     * the frame the swoop began and the frame it ended. Without planes the
     * field is composed per priority (RenderEye), and so is this. */
    unsigned count = parallax != 0.0f && sBandsReady ? DepthPlanes() : 0;

    sParallax = count >= 2 ? 0.0f : parallax;
    sLayerShift = 0;
    C2D_Prepare();
    C3D_DepthTest(false, GPU_ALWAYS, GPU_WRITE_COLOR);
    BlendForget();
    ColourClear(sLogical, clear);
    SceneOn(sLogical);
    Blend(5, false, false);
    StageUnderlay();
    /* As RenderEye composes the 2D field, without its text layer. */
    sLayerExclude = 1;
    if (!(Reg(0) & 128))
    {
        if (count < 2)
            Compose();
        else
            for (int band = (int)count - 1; band >= 0; --band)
            {
                sPriorityMask = BandMask(band);
                sLayerOrigin = parallax * BandDepth(band, count);
                Compose();
            }
        sPriorityMask = SLOTS_ALL;
        sLayerOrigin = 0.0f;
    }
    sLayerExclude = 0;
    C2D_Flush();
    C3D_SetScissor(GPU_SCISSOR_DISABLE, 0, 0, 0, 0);
    C3D_FrameSplit(0);
    BlendForget();
    SceneOn(target);
    C2D_ViewReset();
    Blend(5, false, false);
    C2D_AlphaImageTint(&tint, alpha > 1.0f ? 1.0f : alpha);
    C2D_DrawImageAt((C2D_Image){&sSurface, &logical}, 0, 0, 0, &tint, 1, 1);
    /* ... and softened likewise, as far as it is there. */
    if (blur > 0.005f) SwoopBlur(blur * (alpha > 1.0f ? 1.0f : alpha));
    C2D_Flush();
    C3D_FrameSplit(0);
}

static void RenderVoxel(uint32_t clear, float stereo)
{
    /* The brightness effect (BLDY) on the field's backgrounds and sprites. */
    unsigned control = Reg(0x50), effect = (control >> 6) & 3;
    float bright = effect >= 2 ? Min(Reg(0x54) & 31, 16) / 16.0f : 0.0f;
    VoxelSwoopFrame swoop;

    VoxelSwoop_Frame(&sSwoop, &swoop);
    /* Arriving from the 2D field, the world's light rings down from white -
     * unless the game has an effect of its own on. */
    if (swoop.whiteout > 0.0f && bright <= 0.0f)
        CtrVoxel_SetBrightness(swoop.whiteout, swoop.whiteout, true);
    else
        CtrVoxel_SetBrightness((control & 0x0e) ? bright : 0.0f, (control & 0x10) ? bright : 0.0f,
                               effect == 2);
    if (stereo > 0.0f)
    {
        uint64_t eyesStart = svcGetSystemTick();

        RenderVoxelTo(sTop, 0, clear, true);
        RenderVoxelTo(sTopRight, 1, clear, false);
        sStats.stereoEyesMs = (svcGetSystemTick() - eyesStart) * 1000.0f / SYSCLOCK_ARM11;
    }
    else
        RenderVoxelTo(sTop, -1, clear, true);
}
