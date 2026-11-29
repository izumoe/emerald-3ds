#ifndef CTR_ONLINE_CONFIG_H
#define CTR_ONLINE_CONFIG_H
#include <stdio.h>
#include "3ds_online.h"

/* Parse the user's relay endpoint; action and room code come from the counter. */
int OnlineLink_ReadConfig(FILE *file, const char *dataDir, struct OnlineLinkConfig *out);
#endif
