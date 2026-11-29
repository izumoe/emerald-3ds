/* The Mart's wardrobe service. The clerk keeps its script task locked while
 * this native modal owns input. No shop stock, currency or game save changes. */
extern const u16 gObjectEventPal_Brendan[], gObjectEventPal_May[];
static u8 sWardrobeChoice, sWardrobeFacing;
static bool8 sWardrobeAwaitRelease;
static struct { u8 screen, focus, inside, optFocus; } sWardrobeReturn;
static struct
{
    u8 pixels[4][512], width, height, gender;
    bool8 flip[4], ready;
    u16 palette[16];
} sWardrobeArt;

/* Resolve all art before opening, never from a redraw. Four standing frames
 * are copied once per visit; this is the original walking trainer artwork. */
static bool8 WardrobeLoadArt(void)
{
    unsigned gender = gSaveBlock2Ptr->playerGender ? 1 : 0;
    const struct ObjectEventGraphicsInfo *info = GetObjectEventGraphicsInfo(
        gender ? OBJ_EVENT_GFX_MAY_NORMAL : OBJ_EVENT_GFX_BRENDAN_NORMAL);
    const void *palette = Port_ResolveAssetPointerSized(
        gender ? gObjectEventPal_May : gObjectEventPal_Brendan, 32);
    if (!info || !info->images || !info->anims || !palette
        || info->width <= 0 || info->height <= 0 || info->width > 32 || info->height > 32)
        return FALSE;
    sWardrobeArt.ready = FALSE;
    for (unsigned direction = 0; direction < 4; ++direction)
    {
        static const u8 order[] = {0, 2, 1, 3}; /* front, left, back, right */
        const union AnimCmd *cmd = info->anims[order[direction]];
        const struct SpriteFrameImage *image;
        const void *pixels;
        u32 size;
        if (!cmd || cmd->type < 0)
            return FALSE;
        image = &info->images[cmd->frame.imageValue];
        size = Port_GetSpriteFrameSize(image->data, image->size);
        pixels = Port_ResolveSpriteFramePointer(image->data, size, image->offset);
        if (!pixels || size < (unsigned)info->width * info->height / 2)
            return FALSE;
        memcpy(sWardrobeArt.pixels[direction], pixels, info->width * info->height / 2);
        sWardrobeArt.flip[direction] = cmd->frame.hFlip;
    }
    memcpy(sWardrobeArt.palette, palette, 32);
    sWardrobeArt.width = info->width;
    sWardrobeArt.height = info->height;
    sWardrobeArt.gender = gender;
    sWardrobeArt.ready = TRUE;
    return TRUE;
}

int CtrBottom_OpenWardrobe(void)
{
    /* Script/player locks are expected here. A clerk owns the interaction,
     * so FieldIdle() would incorrectly reject every normal Mart visit. */
    if (!sRes.ready || sWardrobeOpen || CurrentMode() != MODE_FIELD || gMain.callback2 != CB2_Overworld
        || gMain.inBattle || gPaletteFade.active || MenuHelpers_IsLinkActive() || InUnionRoom()
        || sBoxSearch || sFavoritesOpen || sMapFly || sSession.active
        || CtrVideo_BottomInUse() || CtrVideo_BottomWhole() || !WardrobeLoadArt())
        return 0;
    sWardrobeReturn.screen = sScreen;
    sWardrobeReturn.focus = sFocus;
    sWardrobeReturn.inside = sInside;
    sWardrobeReturn.optFocus = sOptFocus;
    sWardrobeChoice = CtrCosmetics_Equipped();
    sWardrobeFacing = 0;
    sWardrobeAwaitRelease = TRUE;
    CtrCosmetics_ClearPreview();
    sWardrobeOpen = TRUE;
    sTouch.active = sTouch.bag = FALSE;
    sTouch.pressed = HIT_NONE;
    sForceRedraw = TRUE;
    return 1;
}

/* Rack interaction: its catalogue style is only a local try-on. Validate
 * the full script value before narrowing, and leave a busy modal untouched. */
int CtrBottom_OpenWardrobeStyle(uint16_t style)
{
    if (style >= CTR_COSMETICS_COUNT || !CtrBottom_OpenWardrobe())
        return 0;
    sWardrobeChoice = (u8)style;
    CtrCosmetics_Preview(sWardrobeChoice);
    return 1;
}

int CtrBottom_WardrobeIsOpen(void)
{
    return sWardrobeOpen;
}

static void WardrobeClose(void)
{
    if (!sWardrobeOpen)
        return;
    CtrCosmetics_ClearPreview();
    sWardrobeOpen = FALSE;
    sScreen = sWardrobeReturn.screen;
    sFocus = sWardrobeReturn.focus;
    sInside = sWardrobeReturn.inside;
    sOptFocus = sWardrobeReturn.optFocus;
    sTouch.active = sTouch.bag = FALSE;
    sTouch.pressed = HIT_NONE;
    sSwallow = TRUE;
    sForceRedraw = TRUE;
}

static bool8 WardrobeCanEquip(void)
{
    return sWardrobeOpen && CtrCosmetics_Status() == CTR_COSMETICS_READY
        && sWardrobeChoice < CTR_COSMETICS_COUNT
        && (CtrCosmetics_Owned() & (1u << sWardrobeChoice))
        && sWardrobeChoice != CtrCosmetics_Equipped();
}

static void WardrobeSelect(u8 style)
{
    if (style >= CTR_COSMETICS_COUNT || CtrCosmetics_Status() == CTR_COSMETICS_SAVING)
        return;
    sWardrobeChoice = style;
    CtrCosmetics_Preview(style);
    sForceRedraw = TRUE;
    PlaySE(SE_SELECT);
}

static void WardrobeEquip(void)
{
    if (!WardrobeCanEquip())
        return;
    CtrCosmetics_Equip(sWardrobeChoice);
    /* The top scene restores the confirmed style until durable STATE ack. */
    CtrCosmetics_ClearPreview();
    sForceRedraw = TRUE;
    PlaySE(SE_SELECT);
}

static void WardrobeKeys(u16 down, bool8 x, u16 held)
{
    if (sWardrobeAwaitRelease)
    {
        if (!held) sWardrobeAwaitRelease = FALSE;
        return;
    }
    if (x || (down & B_BUTTON))
    {
        WardrobeClose();
        PlaySE(SE_SELECT);
    }
    else if (down & DPAD_UP)
        WardrobeSelect((sWardrobeChoice + CTR_COSMETICS_COUNT - 1) % CTR_COSMETICS_COUNT);
    else if (down & DPAD_DOWN)
        WardrobeSelect((sWardrobeChoice + 1) % CTR_COSMETICS_COUNT);
    else if (down & (L_BUTTON | R_BUTTON))
    {
        sWardrobeFacing = (sWardrobeFacing + ((down & L_BUTTON) ? 3 : 1)) % 4;
        sForceRedraw = TRUE;
        PlaySE(SE_SELECT);
    }
    else if (down & A_BUTTON)
        WardrobeEquip();
}

static void WardrobeTap(int x, int y)
{
    if (sWardrobeAwaitRelease) return;
    if (y >= 52 && y < 156 && x >= 130 && x < 312)
        WardrobeSelect((y - 52) / 26);
    else if (y >= 170 && y < 198 && x >= 8 && x < 122)
        WardrobeClose();
    else if (y >= 170 && y < 198 && x >= 130 && x < 312)
        WardrobeEquip();
    else if (y >= 52 && y < 164 && x >= 8 && x < 122)
    {
        sWardrobeFacing = (sWardrobeFacing + 1) % 4;
        sForceRedraw = TRUE;
    }
}

static void SnapshotWardrobe(ViewState *s)
{
    const char *detail = CtrCosmetics_StatusText();
    s->wardrobe.open = sWardrobeOpen;
    s->wardrobe.facing = sWardrobeFacing;
    s->wardrobe.status = CtrCosmetics_Status();
    s->wardrobe.choice = sWardrobeChoice;
    s->wardrobe.equipped = CtrCosmetics_Equipped();
    s->wardrobe.owned = CtrCosmetics_Owned();
    s->wardrobe.generation = CtrCosmetics_Generation();
    snprintf(s->wardrobe.detail, sizeof(s->wardrobe.detail), "%s", detail ? detail : "");
}

/* The boutique's cream hanger and mint tunic, shared with the door sign.
 * Original 15x12 pixel artwork, drawn at 2x directly into the CPU canvas. */
static void DrawWardrobeIcon(int x, int y)
{
    static const char pixels[12][16] = {
        "......111......",
        ".....1...1.....",
        "........1......",
        ".......1.......",
        "......111......",
        "....1122211....",
        "..33222222233..",
        ".3222222222223.",
        ".3322222222233.",
        "...322222223...",
        "...322222223...",
        "...333333333...",
    };
    const u16 colours[] = {0, PackRgb(238, 226, 200), PackRgb(112, 184, 144), PackRgb(36, 77, 68)};
    for (unsigned py = 0; py < ARRAY_COUNT(pixels); ++py)
        for (unsigned px = 0; px < 15; ++px)
            if (pixels[py][px] >= '1' && pixels[py][px] <= '3')
                FillRect(x + px * 2, y + py * 2, 2, 2, colours[pixels[py][px] - '0']);
}

static void DrawWardrobe(const ViewState *s)
{
    static const char *const states[] = {"OFFLINE", "CONNECTING", "READY", "SAVING...", "UNAVAILABLE", "ERROR"};
    char message[192];
    u8 text[192];
    u16 palette[16], rgb[16];
    int oy = PlateEx(6, 4, 308, 28, sEmerald, PLATE_STATE_NORMAL, 0, 30, 3, 0);
    DrawWardrobeIcon(18, 6);
    TextIn(Ascii("WARDROBE"), 6, oy, 308, 28, &sNormal, 'c', STYLE_WHITE, 8);
    snprintf(message, sizeof(message), "PROFILE: %s", s->wardrobe.status < ARRAY_COUNT(states)
             ? states[s->wardrobe.status] : "UNAVAILABLE");
    TextIn(Ascii(message), 10, 33, 300, 18, &sSmall, 'l', STYLE_INK, 2);
    Plate(8, 52, 114, 112, sCreamPlate, PLATE_STATE_NORMAL);
    CtrAvatarPalette_Apply(palette, sWardrobeArt.palette, sWardrobeArt.gender, s->wardrobe.choice);
    for (unsigned i = 0; i < 16; ++i) rgb[i] = Rgb565(palette[i]);
    if (sWardrobeArt.ready)
    {
        int w = sWardrobeArt.width, h = sWardrobeArt.height;
        const u8 *pixels = sWardrobeArt.pixels[s->wardrobe.facing];
        for (int py = 0; py < h; ++py)
            for (int px = 0; px < w; ++px)
            {
                int sx = sWardrobeArt.flip[s->wardrobe.facing] ? w - 1 - px : px;
                unsigned at = ((py / 8) * (w / 8) + sx / 8) * 32 + (py % 8) * 4 + (sx % 8) / 2;
                u8 index = (pixels[at] >> ((sx & 1) * 4)) & 15;
                if (index) FillRect(65 - w * 3 / 2 + px * 3, 54 + py * 3, 3, 3, rgb[index]);
            }
    }
    TextIn(Ascii("L/R: TURN"), 8, 151, 114, 13, &sSmall, 'c', STYLE_GRAY, 2);
    for (unsigned i = 0; i < CTR_COSMETICS_COUNT; ++i)
    {
        bool8 selected = i == s->wardrobe.choice;
        const char *owned = i == s->wardrobe.equipped ? "EQUIPPED"
            : (s->wardrobe.status == CTR_COSMETICS_READY || s->wardrobe.status == CTR_COSMETICS_SAVING)
              && (s->wardrobe.owned & (1u << i)) ? "OWNED" : "PREVIEW";
        oy = PlateEx(130, 52 + i * 26, 182, 24, selected ? sEmerald : sCreamPlate,
                     PLATE_STATE_NORMAL, 0, 30, 3, 0);
        TextIn(Ascii(CtrCosmetics_Name(i)), 134, oy, 91, 24, &sSmall, 'l', selected ? STYLE_WHITE : STYLE_INK, 4);
        TextIn(Ascii(owned), 225, oy, 83, 24, &sSmall, 'r', selected ? STYLE_WHITE : STYLE_GRAY, 4);
    }
    oy = PlateEx(8, 170, 114, 28, sSlate, PLATE_STATE_NORMAL, 0, 30, 3, 0);
    TextIn(Ascii("B: BACK"), 8, oy, 114, 28, &sSmall, 'c', STYLE_WHITE, 4);
    oy = PlateEx(130, 170, 182, 28, WardrobeCanEquip() ? sEmerald : sOffGrey,
                 PLATE_STATE_NORMAL, 0, 30, 3, 0);
    TextIn(Ascii(s->wardrobe.status == CTR_COSMETICS_SAVING ? "SAVING..."
                : s->wardrobe.choice == s->wardrobe.equipped ? "EQUIPPED" : "A: EQUIP"),
           130, oy, 182, 28, &sSmall, 'c', STYLE_WHITE, 4);
    {
        const char *detail = "Overworld palette styles. UP/DOWN to try. A equips your owned style.";
        if (s->wardrobe.status == CTR_COSMETICS_OFFLINE)
            detail = "Preview styles offline. Connect via ONLINE to equip your free starter styles.";
        else if (s->wardrobe.status == CTR_COSMETICS_SAVING)
            detail = "Saving your style. Your confirmed outfit stays on until the server replies.";
        else if (s->wardrobe.status == CTR_COSMETICS_ERROR || s->wardrobe.status == CTR_COSMETICS_UNAVAILABLE)
            detail = s->wardrobe.detail[0] ? s->wardrobe.detail : "Your profile is unavailable. You can still try styles.";
        CtrLocale_ToGame(text, sizeof(text), detail);
        TextLines(text, 10, 204, 300, 14, 2, &sSmall, STYLE_INK, TRUE);
    }
}
