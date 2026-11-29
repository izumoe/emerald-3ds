#include "3ds_online_ui.h"
#include "3ds_online_protocol.h"
#include <stddef.h>
#include <string.h>
#ifdef __3DS__
#include <3ds.h>
#endif

int CtrOnlineUi_NormalizeRoomCode(char out[9], const char *text)
{
    char code[9];
    size_t i;
    if (out == NULL || text == NULL)
        return 0;
    for (i = 0; i < 8; i++)
    {
        unsigned char c = (unsigned char)text[i];
        if (c >= 'a' && c <= 'z')
            c = (unsigned char)(c - 'a' + 'A');
        if (c == 0 || strchr(ONLINE_LINK_CODE_ALPHABET, c) == NULL)
            return 0;
        code[i] = (char)c;
    }
    if (text[8] != '\0')
        return 0;
    for (i = 0; i < 8; i++)
        out[i] = code[i];
    out[8] = '\0';
    return 1;
}

#ifdef __3DS__
static SwkbdCallbackResult ValidateRoomCode(void *user, const char **message,
                                           const char *text, size_t length)
{
    char code[9];
    (void)user;
    if (length == 8 && CtrOnlineUi_NormalizeRoomCode(code, text))
        return SWKBD_CALLBACK_OK;
    *message = "Enter the eight letters and numbers in the room code.";
    return SWKBD_CALLBACK_CONTINUE;
}
#endif

int CtrOnlineUi_ReadRoomCode(char out[9])
{
#ifdef __3DS__
    SwkbdState keyboard;
    char text[9] = {0};
    swkbdInit(&keyboard, SWKBD_TYPE_NORMAL, 2, 8);
    swkbdSetHintText(&keyboard, "Enter the room code");
    swkbdSetButton(&keyboard, SWKBD_BUTTON_LEFT, "Cancel", false);
    swkbdSetButton(&keyboard, SWKBD_BUTTON_RIGHT, "Join", true);
    swkbdSetValidation(&keyboard, SWKBD_FIXEDLEN, SWKBD_FILTER_CALLBACK, 0);
    swkbdSetFilterCallback(&keyboard, ValidateRoomCode, NULL);
    if (swkbdInputText(&keyboard, text, sizeof(text)) != SWKBD_BUTTON_RIGHT)
        return 0;
    return CtrOnlineUi_NormalizeRoomCode(out, text);
#else
    (void)out;
    return 0;
#endif
}
