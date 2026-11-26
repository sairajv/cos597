The schedule list of job 18409637 (u8192, u2048, u1024, t4096_1024, t8192_1024, t8192_512) was re-run in part by job 18414232
(g8192_1024, g8192_512 and the in-job control u2048, plus the closing H_half_u8192).  The second job overwrote the first job's
u2048 and H_half_u8192 files in the parent directory; the first job's versions are kept here (recovered from git).  The report
quotes the first job's uniform-2048 numbers (+74 ms at 8 k, 71 % of tokens beyond 50 ms) and the second's (85 %) separately.
