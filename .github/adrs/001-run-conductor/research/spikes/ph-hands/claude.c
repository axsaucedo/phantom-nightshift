// A program whose process name is claude, as ph looks for: it writes the two files ph reads, and stays.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>

int main(int argc, char **argv) {
    const char *dir = getenv("CLAUDE_CONFIG_DIR"), *id = "none";
    char p[2048];
    if (!dir) return 2;
    for (int i = 1; i + 1 < argc; i++)
        if (!strcmp(argv[i], "--session-id") || !strcmp(argv[i], "--resume")) id = argv[i + 1];
    snprintf(p, sizeof p, "%s/starts", dir);
    FILE *f = fopen(p, "a");
    fprintf(f, "%s %d %s %s\n", id, getpid(), argc > 1 ? argv[1] : "-", getenv("ATTEMPT") ? "in-wrapper" : "BARE");
    fclose(f);
    snprintf(p, sizeof p, "%s/sessions", dir); mkdir(p, 0700);
    snprintf(p, sizeof p, "%s/sessions/%d.json", dir, getpid());
    f = fopen(p, "w"); fprintf(f, "{\"pid\":%d,\"sessionId\":\"%s\"}", getpid(), id); fclose(f);
    snprintf(p, sizeof p, "%s/projects", dir); mkdir(p, 0700);
    snprintf(p, sizeof p, "%s/projects/x", dir); mkdir(p, 0700);
    snprintf(p, sizeof p, "%s/projects/x/%s.jsonl", dir, id);
    f = fopen(p, "a"); fprintf(f, "{}\n"); fclose(f);
    printf("\033]7501;state=working\033\\claude stand-in %s\n", id); fflush(stdout);
    snprintf(p, sizeof p, "%s/fail-%s", dir, id);
    for (int i = 0; i < 9000; i++) {
        if (!access(p, F_OK)) return 1;
        usleep(100000);
    }
    return 0;
}
