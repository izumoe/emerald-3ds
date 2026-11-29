/* Up to four registered key items: the game's normal registered item plus
 * three recent ones. The marker keeps the otherwise unused save bytes from
 * being interpreted as shortcuts in an older save. */
#define FAVORITE_COUNT 4
#define HIT_FAVORITE 0xB0

static u16 FavoriteStored(unsigned i)
{
    const u8 *p = gSaveBlock1Ptr->unused_3D5A;
    if (i >= FAVORITE_COUNT - 1 || memcmp(p, "FV01", 4) != 0)
        return ITEM_NONE;
    return p[4 + i * 2] | (p[5 + i * 2] << 8);
}

static bool8 FavoriteUsable(u16 item)
{
    return item > ITEM_NONE && item < ITEMS_COUNT && CheckBagHasItem(item, 1);
}

static void FavoriteStore(const u16 *items)
{
    u8 *p = gSaveBlock1Ptr->unused_3D5A;
    memcpy(p, "FV01", 4);
    for (unsigned i = 0; i < FAVORITE_COUNT - 1; ++i)
    {
        p[4 + i * 2] = items[i] & 0xff;
        p[5 + i * 2] = items[i] >> 8;
    }
}

/* The bag calls this when REGISTER/DESELECT changes the primary item.
 * Re-registering a saved item moves it to the front, without duplicates. */
u16 CtrFavorites_Register(u16 oldItem, u16 newItem)
{
    u16 items[FAVORITE_COUNT - 1] = {0};
    unsigned n = 0;
    if (newItem != ITEM_NONE && oldItem != newItem && FavoriteUsable(oldItem))
        items[n++] = oldItem;
    for (unsigned i = 0; i < FAVORITE_COUNT - 1 && n < FAVORITE_COUNT - 1; ++i)
    {
        u16 item = FavoriteStored(i);
        bool8 duplicate = item == oldItem || item == newItem;
        for (unsigned j = 0; j < n; ++j)
            if (items[j] == item)
                duplicate = TRUE;
        if (!duplicate && FavoriteUsable(item))
            items[n++] = item;
    }
    /* DESELECT removes this item while keeping the remaining shortcuts. */
    if (newItem == ITEM_NONE && n)
    {
        newItem = items[0];
        for (unsigned i = 1; i < n; ++i)
            items[i - 1] = items[i];
        items[--n] = ITEM_NONE;
    }
    if (n || memcmp(gSaveBlock1Ptr->unused_3D5A, "FV01", 4) == 0)
        FavoriteStore(items);
    return newItem;
}

static u8 FavoriteItems(u16 *out)
{
    u8 n = 0;
    u16 item = gSaveBlock1Ptr->registeredItem;
    if (FavoriteUsable(item))
        out[n++] = item;
    for (unsigned i = 0; i < FAVORITE_COUNT - 1; ++i)
    {
        bool8 duplicate = FALSE;
        item = FavoriteStored(i);
        for (unsigned j = 0; j < n; ++j)
            if (out[j] == item)
                duplicate = TRUE;
        if (!duplicate && FavoriteUsable(item))
            out[n++] = item;
    }
    return n;
}

static bool8 FavoriteSelect(u8 index)
{
    u16 items[FAVORITE_COUNT];
    u8 count = FavoriteItems(items);
    if (index >= count)
        return FALSE;
    if (items[index] != gSaveBlock1Ptr->registeredItem)
        gSaveBlock1Ptr->registeredItem = CtrFavorites_Register(gSaveBlock1Ptr->registeredItem, items[index]);
    return TRUE;
}

static void DrawFavoritePopup(void)
{
    u16 items[FAVORITE_COUNT];
    u8 count = FavoriteItems(items);
    int x = 7, y = 37, w = 155, h = 24 + 25 * count;
    int oy = Plate(x, y, w, h, sCreamPlate, PLATE_STATE_NORMAL);
    TextIn(Ascii("KEY ITEMS"), x + 7, oy + 2, w - 14, 20, &sSmall, 'l', STYLE_GREEN, 0);
    for (unsigned i = 0; i < count; ++i)
    {
        int ry = y + 22 + i * 25;
        const u8 *name = GetItemName(items[i]);
        int plateY = Plate(x + 5, ry, w - 10, 22, i == sFavoriteCursor ? sFieldBlue : sLight, PLATE_STATE_NORMAL);
        TextIn(name, x + 9, plateY, w - 18, 22, FitFont(&sSmall, name, w - 24), 'l',
               i == sFavoriteCursor ? STYLE_WHITE : STYLE_INK, 2);
        AddHit(x + 5, ry, w - 10, 24, HIT_FAVORITE + i);
    }
}
