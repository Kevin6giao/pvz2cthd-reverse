// LD_PRELOAD-style hook, built -nostdlib for Android/ARM32.
// Only long waits are fast-forwarded: the cloud-login timeout lives in multi-second
// sleeps/poll timeouts, while rendering polls use short ones.
#define RTLD_NEXT ((void *)-1L)
extern void *dlsym(void *handle, const char *symbol);

#define BUDGET 600

static int g_budget = BUDGET;

struct timespec {
    long tv_sec;
    long tv_nsec;
};

static int long_enough_ns(const struct timespec *ts) {
    if (!ts) return 0;
    if (ts->tv_sec > 0) return 1;
    return ts->tv_nsec >= 100000000L; /* 100ms */
}

int usleep(unsigned int us) {
    if (g_budget > 0 && us >= 100000u) { g_budget--; return 0; }
    static int (*real)(unsigned int);
    if (!real) real = dlsym(RTLD_NEXT, "usleep");
    return real ? real(us) : 0;
}

unsigned int sleep(unsigned int s) {
    if (g_budget > 0 && s >= 1u) { g_budget--; return 0; }
    static unsigned int (*real)(unsigned int);
    if (!real) real = dlsym(RTLD_NEXT, "sleep");
    return real ? real(s) : 0;
}

int nanosleep(const struct timespec *req, struct timespec *rem) {
    if (g_budget > 0 && long_enough_ns(req)) { g_budget--; return 0; }
    static int (*real)(const struct timespec *, struct timespec *);
    if (!real) real = dlsym(RTLD_NEXT, "nanosleep");
    return real ? real(req, rem) : 0;
}

int poll(void *fds, unsigned long nfds, int timeout) {
    if (g_budget > 0 && timeout > 100) { g_budget--; return 0; }
    static int (*real)(void *, unsigned long, int);
    if (!real) real = dlsym(RTLD_NEXT, "poll");
    return real ? real(fds, nfds, timeout) : 0;
}
