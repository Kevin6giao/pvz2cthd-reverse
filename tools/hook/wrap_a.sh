#!/system/bin/sh
log -t PVZWRAP "A args=$*"
LIBDIR="${0%/*}"
log -t PVZWRAP "A libdir=$LIBDIR"
test -f "$LIBDIR/libpvzfast.so"
log -t PVZWRAP "A so_rc=$?"
"$@"
log -t PVZWRAP "A exited rc=$?"
