# One piece of work: write a start mark, spin a little, write an end mark, exit as told. Builtins only, to be light.
# usage: job.sh NAME EXIT_STATUS SPIN LOG [K], where K holds the job until K jobs have started.
# The place of a mark in the log is its time: each mark is one append to one file, so the order is exact.
echo "start $1" >> "$4"
i=0
while [ $i -lt "$3" ]; do i=$((i + 1)); done
while [ -n "$5" ]; do
    n=0
    while read -r kind _; do [ "$kind" = start ] && n=$((n + 1)); done < "$4"
    [ $n -ge "$5" ] && break
    sleep 0.05
done
echo "end $1" >> "$4"
exit "$2"
