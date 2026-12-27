/* Tries cJSON_Minify with many texts. The README next to this file explains how.
 *
 *   check text TEXT              one text, given by you
 *   check limits                 the fixed texts below
 *   check every LENGTH           every text up to this length, made of seven letters
 *   check random SEED COUNT      so many random texts
 *   check seconds SEED SECONDS   random texts for so long
 *
 * "check apart ..." runs each text in a process of its own, so that a bad text ends only
 * itself, and prints one line for each text: the result, or "not handled".
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

#include "cJSON.h"

#define LONGEST 128
#define LONGEST_EVERY 8

static const char *const limits[] = {
    "",
    "\"",             /* only a quote */
    "\"abc",          /* a text without an end */
    "{\"a\": \"b",
    "\"\\",           /* a backslash as the last letter, inside a text */
    "\"abc\\",
    "\"abc\\\\",
    "\"abc\\\"",      /* the last quote belongs to the text */
    "\\",             /* and outside a text */
    "1 \\",
    "/",              /* a slash as the last letter */
    "1 /",
    "\"a\" /",
    "//",             /* a line comment without an end */
    "1 // abc",
    "1 // abc\n",
    "/*",             /* a block comment, cut at each place */
    "/* ",
    "/* a",
    "/* a *",
    "/* a */",
    "1 /*",
    "1 /* a *",
    "/*/",            /* the old version takes this for a whole comment */
    "/**",
    "/**/",
};

static int apart = 0;
static unsigned long tried = 0;

static void show(const char *text)
{
    const unsigned char *at = (const unsigned char *)text;

    putchar('[');
    for (; *at; at++)
    {
        if (*at < ' ' || *at > '~')
        {
            printf("\\x%02x", *at);
        }
        else
        {
            putchar(*at);
        }
    }
    putchar(']');
}

/* Gives back a copy in memory of exactly the needed size: the letters and the end mark. In
 * larger memory, nobody would notice reading past the end. The caller owns and frees it. */
static char *copy(const char *text)
{
    size_t size = strlen(text) + 1;
    char *own = malloc(size);

    if (own == NULL)
    {
        fputs("no memory left\n", stderr);
        exit(2);
    }
    memcpy(own, text, size);
    return own;
}

static void minify(const char *text, int print)
{
    char *own = copy(text);

    cJSON_Minify(own);
    if (print)
    {
        show(text);
        fputs(" -> ", stdout);
        show(own);
        putchar('\n');
    }
    free(own);
}

/* The messages of the child are thrown away. Only whether it ended well is used. */
static void minify_apart(const char *text)
{
    int status = 0;
    pid_t child;

    fflush(stdout);
    child = fork();
    if (child == 0)
    {
        if (freopen("/dev/null", "w", stderr) == NULL)
        {
            _exit(2);
        }
        minify(text, 1);
        fflush(stdout);
        _exit(0);
    }
    if (child < 0 || waitpid(child, &status, 0) != child)
    {
        perror("check");
        exit(2);
    }
    if (status != 0)
    {
        show(text);
        fputs(" -> not handled\n", stdout);
    }
}

static void try_text(const char *text, int print)
{
    tried++;
    if (apart)
    {
        minify_apart(text);
    }
    else
    {
        minify(text, print);
    }
}

static void try_every(size_t length)
{
    static const char letters[] = "\"\\/* \na";
    const size_t count = sizeof(letters) - 1;
    char text[LONGEST_EVERY + 1];
    size_t size;

    for (size = 0; size <= length; size++)
    {
        size_t which[LONGEST_EVERY] = {0};
        size_t at;

        for (;;)
        {
            for (at = 0; at < size; at++)
            {
                text[at] = letters[which[at]];
            }
            text[size] = '\0';
            try_text(text, 0);
            /* Count on, like the wheels of a mileage counter. */
            for (at = 0; at < size && ++which[at] == count; at++)
            {
                which[at] = 0;
            }
            if (at == size)
            {
                break;
            }
        }
    }
}

/* A small generator of our own (splitmix64), so that a seed means the same everywhere. */
static uint64_t state;

static uint64_t draw(uint64_t below)
{
    uint64_t value = (state += 0x9e3779b97f4a7c15u);

    value = (value ^ (value >> 30)) * 0xbf58476d1ce4e5b9u;
    value = (value ^ (value >> 27)) * 0x94d049bb133111ebu;
    return (value ^ (value >> 31)) % below;
}

static void try_random(void)
{
    /* Mostly the letters that matter to the function. */
    static const char letters[] = "\"\"\"\\\\///**  \t\r\nab1{}:,";
    char text[LONGEST];
    size_t size = draw(draw(2) ? 12 : LONGEST);
    size_t at;

    for (at = 0; at < size; at++)
    {
        uint64_t which = draw(sizeof(letters) + 1);

        text[at] = which < sizeof(letters) - 1 ? letters[which] : (char)(128 + draw(128));
    }
    text[size] = '\0';
    try_text(text, 0);
}

static double now(void)
{
    struct timespec time;

    clock_gettime(CLOCK_MONOTONIC, &time);
    return (double)time.tv_sec + (double)time.tv_nsec / 1e9;
}

static unsigned long number(const char *text)
{
    char *end;
    unsigned long value = strtoul(text, &end, 10);

    if (*text < '0' || *text > '9' || *end)
    {
        fprintf(stderr, "not a number: %s\n", text);
        exit(2);
    }
    return value;
}

int main(int count, char **words)
{
    const char *seed = NULL;
    size_t at;

    if (count > 1 && strcmp(words[1], "apart") == 0)
    {
        apart = 1;
        count--;
        words++;
    }
    if (count == 3 && strcmp(words[1], "text") == 0)
    {
        try_text(words[2], 1);
        return 0;
    }
    if (count == 2 && strcmp(words[1], "limits") == 0)
    {
        for (at = 0; at < sizeof(limits) / sizeof(limits[0]); at++)
        {
            try_text(limits[at], 1);
        }
    }
    else if (count == 3 && strcmp(words[1], "every") == 0
             && number(words[2]) <= LONGEST_EVERY)
    {
        try_every(number(words[2]));
    }
    else if (count == 4 && strcmp(words[1], "random") == 0)
    {
        unsigned long left = number(words[3]);

        seed = words[2];
        for (state = number(seed); left > 0; left--)
        {
            try_random();
        }
    }
    else if (count == 4 && strcmp(words[1], "seconds") == 0)
    {
        double end = now() + (double)number(words[3]);

        seed = words[2];
        for (state = number(seed); now() < end;)
        {
            try_random();
        }
    }
    else
    {
        fputs("usage: check [apart] text TEXT | limits | every LENGTH (up to 8)\n"
              "                     | random SEED COUNT | seconds SEED SECONDS\n", stderr);
        return 2;
    }
    if (seed != NULL)
    {
        printf("seed %s, ", seed);
    }
    printf("%lu texts tried\n", tried);
    return 0;
}
