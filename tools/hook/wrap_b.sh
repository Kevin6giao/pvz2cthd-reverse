#!/system/bin/sh
log -t PVZWRAP "B libdir=${0%/*}"
exec "$@"
