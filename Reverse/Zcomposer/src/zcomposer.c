#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include <unistd.h>
#include <curl/curl.h>

#define API "https://www.wikifunctions.org/w/api.php"
/* Wikimedia require identifiable traffic. */
#define UA  "zcomposer/1.0 (https://ctf.hackitbraw.site/; d4rv3sh@gmail.com)"

#define E_RATE "rate limited upstream - out.txt is solvable offline"
#define E_DOWN "orchestrator unreachable - out.txt is solvable offline"

/* One nested Z7. %s is the caller's input, JSON-escaped, in both slots. */
static const char ZTMPL[] =
"{\"Z1K1\":\"Z7\",\"Z7K1\":\"Z10000\",\"Z10000K1\":"
  "{\"Z1K1\":\"Z7\",\"Z7K1\":\"Z10000\",\"Z10000K1\":"
    "{\"Z1K1\":\"Z7\",\"Z7K1\":\"Z10052\",\"Z10052K1\":"
      "{\"Z1K1\":\"Z7\",\"Z7K1\":\"Z10944\",\"Z10944K1\":"
        "{\"Z1K1\":\"Z7\",\"Z7K1\":\"Z10018\",\"Z10018K1\":"
          "{\"Z1K1\":\"Z7\",\"Z7K1\":\"Z10012\",\"Z10012K1\":"
            "{\"Z1K1\":\"Z7\",\"Z7K1\":\"Z14613\",\"Z14613K1\":"
              "{\"Z1K1\":\"Z7\",\"Z7K1\":\"Z10047\",\"Z10047K1\":"
                "{\"Z1K1\":\"Z7\",\"Z7K1\":\"Z10366\",\"Z10366K1\":\"%s\"}},"
              "\"Z14613K2\":\"0123456789abcdef\","
              "\"Z14613K3\":\"789abcdef0123456\"}}}}},"
    "\"Z10000K2\":\"|\"},"
  "\"Z10000K2\":{\"Z1K1\":\"Z7\",\"Z7K1\":\"Z10124\",\"Z10124K1\":\"%s\"}}";

struct buf { char *p; size_t n; };

static size_t sink(void *data, size_t sz, size_t nm, void *ud)
{
    struct buf *b = ud;
    size_t add = sz * nm;
    char *q = realloc(b->p, b->n + add + 1);
    if (!q) return 0;
    b->p = q;
    memcpy(b->p + b->n, data, add);
    b->n += add;
    b->p[b->n] = 0;
    return add;
}

static long retry_after;

static size_t hdr(char *h, size_t sz, size_t nm, void *ud)
{
    size_t n = sz * nm;
    (void)ud;
    if (n > 12 && !strncasecmp(h, "retry-after:", 12)) {
        long v = strtol(h + 12, NULL, 10);
        if (v > 0 && v < 120) retry_after = v;
    }
    return n;
}

/* JSON-escape s into a fresh buffer. */
static char *jesc(const char *s)
{
    size_t n = strlen(s);
    char *o = malloc(n * 6 + 1), *w = o;
    if (!o) return NULL;
    for (; *s; s++) {
        unsigned char c = (unsigned char)*s;
        if (c == '"' || c == '\\') { *w++ = '\\'; *w++ = (char)c; }
        else if (c == '\n') { *w++ = '\\'; *w++ = 'n'; }
        else if (c == '\r') { *w++ = '\\'; *w++ = 'r'; }
        else if (c == '\t') { *w++ = '\\'; *w++ = 't'; }
        else if (c < 0x20) { w += sprintf(w, "\\u%04x", c); }
        else *w++ = (char)c;
    }
    *w = 0;
    return o;
}

/* Locate the Z22K1 value inside the escaped envelope string and print it. */
static int emit(const char *body)
{
    const char *p = strstr(body, "\\\"Z22K1\\\":");
    if (!p) return -1;
    p += 10;
    if (*p == '{') {                       /* {"Z1K1":"Z6","Z6K1":"..."} form */
        p = strstr(p, "\\\"Z6K1\\\":");
        if (!p) return -1;
        p += 9;
    }
    if (strncmp(p, "\\\"", 2)) return -1;
    p += 2;
    for (; *p; p++) {
        if (p[0] == '\\' && p[1] == '\\') { putchar('\\'); p++; continue; }
        if (p[0] == '\\' && p[1] == '\"') break;                  /* closing quote */
        putchar(*p);
    }
    putchar('\n');
    return 0;
}

int main(int argc, char **argv)
{
    if (argc != 2) return 1;

    char *esc = jesc(argv[1]);
    if (!esc) return 1;

    size_t need = sizeof(ZTMPL) + 2 * strlen(esc) + 1;
    char *zobj = malloc(need);
    if (!zobj) return 1;
    snprintf(zobj, need, ZTMPL, esc, esc);
    free(esc);

    curl_global_init(CURL_GLOBAL_DEFAULT);
    CURL *c = curl_easy_init();
    if (!c) { fputs(E_DOWN, stderr); fputc('\n', stderr); return 3; }

    char *enc = curl_easy_escape(c, zobj, 0);
    free(zobj);
    if (!enc) return 1;

    size_t ulen = strlen(API) + strlen(enc) + 96;
    char *url = malloc(ulen);
    if (!url) return 1;
    snprintf(url, ulen, "%s?action=wikilambda_function_call&format=json"
                        "&wikilambda_function_call_zobject=%s", API, enc);
    curl_free(enc);

    struct buf b = { NULL, 0 };
    curl_easy_setopt(c, CURLOPT_URL, url);
    curl_easy_setopt(c, CURLOPT_USERAGENT, UA);
    curl_easy_setopt(c, CURLOPT_WRITEFUNCTION, sink);
    curl_easy_setopt(c, CURLOPT_WRITEDATA, &b);
    curl_easy_setopt(c, CURLOPT_HEADERFUNCTION, hdr);
    curl_easy_setopt(c, CURLOPT_FOLLOWLOCATION, 1L);
    curl_easy_setopt(c, CURLOPT_TIMEOUT, 120L);
    curl_easy_setopt(c, CURLOPT_CONNECTTIMEOUT, 20L);

    int rc = 3;
    for (int attempt = 0; attempt < 2; attempt++) {
        free(b.p); b.p = NULL; b.n = 0;
        retry_after = 0;

        CURLcode r = curl_easy_perform(c);
        if (r != CURLE_OK) { rc = 3; break; }

        long http = 0;
        curl_easy_getinfo(c, CURLINFO_RESPONSE_CODE, &http);

        if (http == 429) {
            if (attempt == 0) { sleep(retry_after > 0 ? (unsigned)retry_after : 5u); continue; }
            rc = 2; break;
        }
        if (http >= 500) { rc = 3; break; }
        if (http != 200) { rc = 3; break; }

        rc = emit(b.p) == 0 ? 0 : 3;
        break;
    }

    free(b.p);
    free(url);
    curl_easy_cleanup(c);
    curl_global_cleanup();

    if (rc == 2) { fputs(E_RATE, stderr); fputc('\n', stderr); }
    else if (rc == 3) { fputs(E_DOWN, stderr); fputc('\n', stderr); }
    return rc;
}
