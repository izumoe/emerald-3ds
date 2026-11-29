/* A read-only search of the Pokémon in the PC. The in-game PC script waits
 * while this view is open; no Pokémon or save data is changed by a search. */
#define BOX_SEARCH_KEYS 0x40
#define BOX_SEARCH_SPACE 0x70
#define BOX_SEARCH_ERASE 0x71
#define BOX_SEARCH_GO 0x72
#define BOX_SEARCH_BACK 0x73
#define BOX_SEARCH_PREV 0x74
#define BOX_SEARCH_NEXT 0x75
#define BOX_SEARCH_RESULT 0x78
#define BOX_SEARCH_PER_PAGE 5
#define BOX_SEARCH_QUERY_MAX 20

static const char *const sBoxSearchRows[] = {"QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM", "0123456789"};
static const char sBoxSearchKeys[] = "QWERTYUIOPASDFGHJKLZXCVBNM0123456789";
static char sBoxSearchQuery[BOX_SEARCH_QUERY_MAX + 1];
static u16 sBoxSearchMatches[TOTAL_BOXES_COUNT * IN_BOX_COUNT];
static u16 sBoxSearchCount;
static u8 sBoxSearchPage;
static bool8 sBoxSearchResults;

/* The keyboard is Latin, and matching treats upper/lower case and common
 * accented Latin letters alike. The stored names retain their game encoding. */
static char BoxSearchCharacter(u8 ch)
{
    if (ch >= CHAR_A && ch <= CHAR_Z) return 'A' + ch - CHAR_A;
    if (ch >= CHAR_a && ch <= CHAR_z) return 'A' + ch - CHAR_a;
    if (ch >= CHAR_0 && ch <= CHAR_9) return '0' + ch - CHAR_0;
    switch (ch)
    {
    case CHAR_SPACE: return ' ';
    case CHAR_HYPHEN: return '-';
    case CHAR_PERIOD: return '.';
    case CHAR_A_GRAVE: case CHAR_A_ACUTE: case CHAR_A_CIRCUMFLEX:
    case CHAR_a_GRAVE: case CHAR_a_ACUTE: case CHAR_a_CIRCUMFLEX:
    case CHAR_A_DIAERESIS: case CHAR_a_DIAERESIS: case CHAR_A_TILDE: case CHAR_a_TILDE: return 'A';
    case CHAR_E_GRAVE: case CHAR_E_ACUTE: case CHAR_E_CIRCUMFLEX: case CHAR_E_DIAERESIS:
    case CHAR_e_GRAVE: case CHAR_e_ACUTE: case CHAR_e_CIRCUMFLEX: case CHAR_e_DIAERESIS: return 'E';
    case CHAR_I_GRAVE: case CHAR_I_ACUTE: case CHAR_I_CIRCUMFLEX: case CHAR_I_DIAERESIS:
    case CHAR_i_GRAVE: case CHAR_i_ACUTE: case CHAR_i_CIRCUMFLEX: case CHAR_i_DIAERESIS: return 'I';
    case CHAR_O_GRAVE: case CHAR_O_ACUTE: case CHAR_O_CIRCUMFLEX:
    case CHAR_o_GRAVE: case CHAR_o_ACUTE: case CHAR_o_CIRCUMFLEX:
    case CHAR_O_TILDE: case CHAR_o_TILDE: case CHAR_O_DIAERESIS: case CHAR_o_DIAERESIS: return 'O';
    case CHAR_U_GRAVE: case CHAR_U_ACUTE: case CHAR_U_CIRCUMFLEX:
    case CHAR_u_GRAVE: case CHAR_u_ACUTE: case CHAR_u_CIRCUMFLEX:
    case CHAR_U_DIAERESIS: case CHAR_u_DIAERESIS: return 'U';
    case CHAR_N_TILDE: case CHAR_n_TILDE: return 'N';
    case CHAR_C_CEDILLA: case CHAR_c_CEDILLA: return 'C';
    default: return 0;
    }
}

static bool8 BoxSearchContains(const u8 *text, const char *query)
{
    if (!text || !query[0])
        return FALSE;
    for (unsigned i = 0; i < 64 && text[i] != EOS; ++i)
    {
        unsigned j = 0;
        while (query[j] && i + j < 64 && text[i + j] != EOS
            && BoxSearchCharacter(text[i + j]) == query[j])
            ++j;
        if (!query[j])
            return TRUE;
    }
    return FALSE;
}

static bool8 BoxSearchMonMatches(u8 box, u8 slot, const char *query)
{
    u8 nick[POKEMON_NAME_LENGTH + 1];
    u16 species, item;
    bool8 egg;

    if (!GetBoxMonDataAt(box, slot, MON_DATA_SANITY_HAS_SPECIES))
        return FALSE;
    GetBoxMonNickAt(box, slot, nick);
    if (BoxSearchContains(nick, query))
        return TRUE;
    egg = GetBoxMonDataAt(box, slot, MON_DATA_SANITY_IS_EGG)
       || GetBoxMonDataAt(box, slot, MON_DATA_SANITY_IS_BAD_EGG);
    if (egg)
        return FALSE;
    species = GetBoxMonDataAt(box, slot, MON_DATA_SPECIES);
    if (species == SPECIES_NONE || species >= NUM_SPECIES)
        return FALSE;
    if (BoxSearchContains(gSpeciesNames[species], query))
        return TRUE;
    for (unsigned i = 0; i < 2; ++i)
    {
        u8 type = gSpeciesInfo[species].types[i];
        if (type < NUMBER_OF_MON_TYPES && BoxSearchContains(gTypeNames[type], query))
            return TRUE;
    }
    item = GetBoxMonDataAt(box, slot, MON_DATA_HELD_ITEM);
    return item != ITEM_NONE && item < ITEMS_COUNT && BoxSearchContains(GetItemName(item), query);
}

static void BoxSearchRun(void)
{
    sBoxSearchCount = 0;
    for (u8 box = 0; box < TOTAL_BOXES_COUNT; ++box)
        for (u8 slot = 0; slot < IN_BOX_COUNT; ++slot)
            if (BoxSearchMonMatches(box, slot, sBoxSearchQuery))
                sBoxSearchMatches[sBoxSearchCount++] = box * IN_BOX_COUNT + slot;
    sBoxSearchPage = 0;
    sBoxSearchResults = TRUE;
    sForceRedraw = TRUE;
    PlaySE(SE_SELECT);
}

/* Called by the PC event; a failed resource load must not leave its script
 * waiting for a view that cannot be displayed. */
bool8 Port_BeginBoxSearch(void)
{
    if (!sRes.ready)
        return FALSE;
    sBoxSearchQuery[0] = '\0';
    sBoxSearchResults = FALSE;
    sBoxSearchCount = sBoxSearchPage = 0;
    sBoxSearch = TRUE;
    sForceRedraw = TRUE;
    return TRUE;
}

static void BoxSearchBack(void)
{
    if (sBoxSearchResults)
        sBoxSearchResults = FALSE;
    else
    {
        sBoxSearch = FALSE;
        sSwallow = TRUE;
        gSpecialVar_Result = FALSE;
        ScriptContext_Enable();
    }
    sForceRedraw = TRUE;
    PlaySE(SE_SELECT);
}

static void BoxSearchSubmit(void)
{
    if (!sBoxSearchResults && sBoxSearchQuery[0])
        BoxSearchRun();
}

static void BoxSearchPage(int direction)
{
    unsigned pages = (sBoxSearchCount + BOX_SEARCH_PER_PAGE - 1) / BOX_SEARCH_PER_PAGE;
    if (pages > 1)
    {
        sBoxSearchPage = (sBoxSearchPage + pages + direction) % pages;
        sForceRedraw = TRUE;
        PlaySE(SE_SELECT);
    }
}

/* Return to the ordinary storage menu with the chosen box already selected. */
static void BoxSearchChoose(u8 row)
{
    unsigned n = sBoxSearchPage * BOX_SEARCH_PER_PAGE + row;
    if (!sBoxSearchResults || row >= BOX_SEARCH_PER_PAGE || n >= sBoxSearchCount)
        return;
    gPokemonStoragePtr->currentBox = sBoxSearchMatches[n] / IN_BOX_COUNT;
    gSpecialVar_Result = 2;
    sBoxSearch = FALSE;
    sSwallow = TRUE;
    sForceRedraw = TRUE;
    PlaySE(SE_SELECT);
    ScriptContext_Enable();
}

static void BoxSearchTap(u8 id)
{
    unsigned len = strlen(sBoxSearchQuery);
    if (!sBoxSearchResults && id >= BOX_SEARCH_KEYS && id < BOX_SEARCH_KEYS + sizeof(sBoxSearchKeys) - 1)
    {
        if (len < BOX_SEARCH_QUERY_MAX)
        {
            sBoxSearchQuery[len] = sBoxSearchKeys[id - BOX_SEARCH_KEYS];
            sBoxSearchQuery[len + 1] = '\0';
            sForceRedraw = TRUE;
            PlaySE(SE_SELECT);
        }
    }
    else if (!sBoxSearchResults && id == BOX_SEARCH_SPACE && len && len < BOX_SEARCH_QUERY_MAX)
    {
        sBoxSearchQuery[len] = ' ';
        sBoxSearchQuery[len + 1] = '\0';
        sForceRedraw = TRUE;
        PlaySE(SE_SELECT);
    }
    else if (!sBoxSearchResults && id == BOX_SEARCH_ERASE && len)
    {
        sBoxSearchQuery[len - 1] = '\0';
        sForceRedraw = TRUE;
        PlaySE(SE_SELECT);
    }
    else if (id == BOX_SEARCH_GO)
        BoxSearchSubmit();
    else if (id == BOX_SEARCH_BACK)
        BoxSearchBack();
    else if (id == BOX_SEARCH_PREV)
        BoxSearchPage(-1);
    else if (id == BOX_SEARCH_NEXT)
        BoxSearchPage(1);
    else if (id >= BOX_SEARCH_RESULT && id < BOX_SEARCH_RESULT + BOX_SEARCH_PER_PAGE)
        BoxSearchChoose(id - BOX_SEARCH_RESULT);
}

static void BoxSearchButton(int x, int y, int w, const char *label, u8 hit, bool8 enabled)
{
    int oy = Plate(x, y, w, 23, enabled ? sLight : sOffGrey, PLATE_STATE_NORMAL);
    const u8 *text = Ascii(label);
    TextIn(text, x, oy, w, 23, FitFont(&sSmall, text, w - 6), 'c', enabled ? STYLE_INK : STYLE_GRAY, 3);
    if (enabled)
        AddHit(x, y - 2, w, 27, hit);
}

static void DrawBoxSearch(void)
{
    char caption[48];
    int oy = Plate(8, 7, 304, 25, sEmerald, PLATE_STATE_NORMAL);
    TextIn(Ascii("SEARCH BOXES"), 14, oy, 292, 25, &sNormal, 'l', STYLE_WHITE, 3);
    oy = Plate(8, 35, 304, 29, sCreamPlate, PLATE_STATE_NORMAL);
    TextIn(Ascii(sBoxSearchQuery[0] ? sBoxSearchQuery : "NAME, TYPE OR HELD ITEM"), 15, oy, 290, 29,
           &sNormal, 'l', sBoxSearchQuery[0] ? STYLE_INK : STYLE_GRAY, 3);
    if (!sBoxSearchResults)
    {
        unsigned key = 0;
        for (unsigned row = 0; row < ARRAY_COUNT(sBoxSearchRows); ++row)
        {
            int count = strlen(sBoxSearchRows[row]);
            int start = (W - count * 29) / 2;
            for (int col = 0; col < count; ++col, ++key)
            {
                int x = start + col * 29, y = 67 + row * 29;
                char label[2] = {sBoxSearchRows[row][col], 0};
                BoxSearchButton(x, y, 26, label, BOX_SEARCH_KEYS + key, TRUE);
            }
        }
        BoxSearchButton(8, 190, 63, "BACK", BOX_SEARCH_BACK, TRUE);
        BoxSearchButton(76, 190, 62, "SPACE", BOX_SEARCH_SPACE, sBoxSearchQuery[0] != 0);
        BoxSearchButton(143, 190, 61, "ERASE", BOX_SEARCH_ERASE, sBoxSearchQuery[0] != 0);
        BoxSearchButton(209, 190, 103, "SEARCH", BOX_SEARCH_GO, sBoxSearchQuery[0] != 0);
        TextIn(Ascii("NICKNAME, SPECIES, TYPE OR ITEM"), 8, 216, 304, 16, &sSmall, 'c', STYLE_GRAY, 0);
    }
    else
    {
        unsigned pages = (sBoxSearchCount + BOX_SEARCH_PER_PAGE - 1) / BOX_SEARCH_PER_PAGE;
        snprintf(caption, sizeof(caption), "%u FOUND  %u/%u", (unsigned)sBoxSearchCount,
                 sBoxSearchPage + 1u, pages ? pages : 1u);
        TextIn(Ascii(caption), 12, 67, 296, 16, &sSmall, 'l', STYLE_GREEN, 0);
        if (!sBoxSearchCount)
            TextIn(Ascii("NO MATCHING POKEMON"), 12, 88, 296, 72, &sNormal, 'c', STYLE_GRAY, 0);
        for (unsigned i = 0; i < BOX_SEARCH_PER_PAGE; ++i)
        {
            unsigned n = sBoxSearchPage * BOX_SEARCH_PER_PAGE + i;
            u8 nick[POKEMON_NAME_LENGTH + 1];
            unsigned box, slot;
            int y = 83 + i * 21;
            if (n >= sBoxSearchCount)
                break;
            box = sBoxSearchMatches[n] / IN_BOX_COUNT;
            slot = sBoxSearchMatches[n] % IN_BOX_COUNT;
            if (i & 1)
                FillRgb(12, y, 296, 20, sOddRow);
            GetBoxMonNickAt(box, slot, nick);
            StyledStr(FitFont(&sSmall, nick, 85), nick, 17, y + 4, STYLE_INK);
            StyledStr(FitFont(&sSmall, GetBoxNamePtr(box), 65), GetBoxNamePtr(box), 108, y + 4, STYLE_INK);
            snprintf(caption, sizeof(caption), "ROW %u  COL %u", slot / IN_BOX_COLUMNS + 1, slot % IN_BOX_COLUMNS + 1);
            StyledStr(&sSmall, Ascii(caption), 186, y + 4, STYLE_INK);
            AddHit(12, y, 296, 20, BOX_SEARCH_RESULT + i);
        }
        BoxSearchButton(8, 196, 78, "BACK", BOX_SEARCH_BACK, TRUE);
        BoxSearchButton(133, 196, 80, "PREV", BOX_SEARCH_PREV, pages > 1);
        BoxSearchButton(232, 196, 80, "NEXT", BOX_SEARCH_NEXT, pages > 1);
        TextIn(Ascii("TAP A RESULT FOR STORAGE"), 8, 220, 304, 14, &sSmall, 'c', STYLE_GRAY, 0);
    }
}
