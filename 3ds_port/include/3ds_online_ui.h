#ifndef CTR_ONLINE_UI_H
#define CTR_ONLINE_UI_H

/* Room codes are eight ASCII letters or digits, displayed in uppercase. */
int CtrOnlineUi_NormalizeRoomCode(char out[9], const char *text);
/* The native keyboard runs before a connection starts. Zero means cancelled
 * or unavailable; a submitted code has already passed validation. */
int CtrOnlineUi_ReadRoomCode(char out[9]);

#endif
