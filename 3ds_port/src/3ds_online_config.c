#include "3ds_online_config.h"
#include <ctype.h>
#include <stdlib.h>
#include <string.h>

static char *Trim(char *s)
{
    char *end;
    while (isspace((unsigned char)*s)) ++s;
    end = s + strlen(s);
    while (end > s && isspace((unsigned char)end[-1])) --end;
    *end = 0;
    return s;
}

static int Copy(char *out, size_t size, const char *value)
{
    if (!*value || strlen(value) >= size) return 0;
    memcpy(out, value, strlen(value) + 1);
    return 1;
}

int OnlineLink_ReadConfig(FILE *file, const char *dataDir, struct OnlineLinkConfig *out)
{
    struct OnlineLinkConfig config;
    char line[384], ca[256] = "online-ca.der";
    unsigned seen = 0, lines = 0;
    if (!file || !out || !dataDir) return 0;
    memset(&config, 0, sizeof(config));
    config.capacity = 2;
    while (fgets(line, sizeof(line), file))
    {
        char *key, *value, *equal, *end;
        unsigned bit;
        long number;
        if (++lines > 64 || (!strchr(line, '\n') && !feof(file))) return 0;
        key = Trim(line);
        if (!*key || *key == '#' || *key == ';') continue;
        equal = strchr(key, '=');
        if (!equal) return 0;
        *equal = 0;
        key = Trim(key); value = Trim(equal + 1);
        if (!strcmp(key, "server"))
        {
            bit = 1;
            if (!Copy(config.host, sizeof(config.host), value)) return 0;
        }
        else if (!strcmp(key, "port"))
        {
            bit = 2;
            number = strtol(value, &end, 10);
            if (!*value || *end || number < 1 || number > 65535) return 0;
            config.port = (uint16_t)number;
        }
        else if (!strcmp(key, "server_name"))
        {
            bit = 4;
            if (!Copy(config.serverName, sizeof(config.serverName), value)) return 0;
        }
        else if (!strcmp(key, "ca_file"))
        {
            bit = 8;
            if (!Copy(ca, sizeof(ca), value)) return 0;
        }
        else if (!strcmp(key, "insecure_loopback"))
        {
            bit = 16;
            if (strcmp(value, "0") && strcmp(value, "1")) return 0;
            config.insecureLoopback = value[0] == '1';
        }
        else return 0;
        if (seen & bit) return 0;
        seen |= bit;
    }
    if (ferror(file) || (seen & 3) != 3) return 0;
    if (!config.insecureLoopback && !(seen & 4)) return 0;
    if (!config.serverName[0]) memcpy(config.serverName, config.host, sizeof(config.host));
    if (ca[0] == '/' || strchr(ca, ':'))
    {
        if (!Copy(config.caPath, sizeof(config.caPath), ca)) return 0;
    }
    else if (snprintf(config.caPath, sizeof(config.caPath), "%s%s", dataDir, ca) >= (int)sizeof(config.caPath)) return 0;
    *out = config;
    return 1;
}
