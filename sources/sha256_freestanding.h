/* Minimal SHA-256, no libc, no stdint.
 *
 * Self-contained typedefs so the includer needs nothing. Used by the WBI QA
 * payload to hash /usr/lib/appFw.so inside the camera. Verified on the host
 * against `shasum -a 256` before every build (see builders/test_sha256.c).
 */
#ifndef SHA256_FREESTANDING_H
#define SHA256_FREESTANDING_H

typedef unsigned char sha_u8;
typedef unsigned int sha_u32;
typedef unsigned long long sha_u64;

static const sha_u32 sha256_k[64] = {
    0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u,
    0x3956c25bu, 0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u,
    0xd807aa98u, 0x12835b01u, 0x243185beu, 0x550c7dc3u,
    0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u, 0xc19bf174u,
    0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
    0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau,
    0x983e5152u, 0xa831c66du, 0xb00327c8u, 0xbf597fc7u,
    0xc6e00bf3u, 0xd5a79147u, 0x06ca6351u, 0x14292967u,
    0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu, 0x53380d13u,
    0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
    0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u,
    0xd192e819u, 0xd6990624u, 0xf40e3585u, 0x106aa070u,
    0x19a4c116u, 0x1e376c08u, 0x2748774cu, 0x34b0bcb5u,
    0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu, 0x682e6ff3u,
    0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
    0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u
};

typedef struct {
    sha_u32 h[8];
    sha_u64 bits;
    sha_u8 buf[64];
    sha_u32 n;
} sha256_ctx;

static sha_u32 sha256_ror(sha_u32 x, int n) {
    return (x >> n) | (x << (32 - n));
}

static void sha256_init(sha256_ctx *c) {
    c->h[0] = 0x6a09e667u; c->h[1] = 0xbb67ae85u;
    c->h[2] = 0x3c6ef372u; c->h[3] = 0xa54ff53au;
    c->h[4] = 0x510e527fu; c->h[5] = 0x9b05688cu;
    c->h[6] = 0x1f83d9abu; c->h[7] = 0x5be0cd19u;
    c->bits = 0;
    c->n = 0;
}

static void sha256_compress(sha256_ctx *c, const sha_u8 *p) {
    sha_u32 w[64];
    sha_u32 a, b, cc, d, e, f, g, h, t1, t2;
    int i;

    for (i = 0; i < 16; i++) {
        w[i] = ((sha_u32)p[i * 4] << 24) | ((sha_u32)p[i * 4 + 1] << 16) |
               ((sha_u32)p[i * 4 + 2] << 8) | (sha_u32)p[i * 4 + 3];
    }
    for (i = 16; i < 64; i++) {
        sha_u32 s0 = sha256_ror(w[i - 15], 7) ^ sha256_ror(w[i - 15], 18) ^ (w[i - 15] >> 3);
        sha_u32 s1 = sha256_ror(w[i - 2], 17) ^ sha256_ror(w[i - 2], 19) ^ (w[i - 2] >> 10);
        w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }

    a = c->h[0]; b = c->h[1]; cc = c->h[2]; d = c->h[3];
    e = c->h[4]; f = c->h[5]; g = c->h[6]; h = c->h[7];

    for (i = 0; i < 64; i++) {
        sha_u32 s1 = sha256_ror(e, 6) ^ sha256_ror(e, 11) ^ sha256_ror(e, 25);
        sha_u32 ch = (e & f) ^ ((~e) & g);
        sha_u32 s0 = sha256_ror(a, 2) ^ sha256_ror(a, 13) ^ sha256_ror(a, 22);
        sha_u32 mj = (a & b) ^ (a & cc) ^ (b & cc);
        t1 = h + s1 + ch + sha256_k[i] + w[i];
        t2 = s0 + mj;
        h = g; g = f; f = e;
        e = d + t1;
        d = cc; cc = b; b = a;
        a = t1 + t2;
    }

    c->h[0] += a; c->h[1] += b; c->h[2] += cc; c->h[3] += d;
    c->h[4] += e; c->h[5] += f; c->h[6] += g; c->h[7] += h;
}

static void sha256_update(sha256_ctx *c, const sha_u8 *p, sha_u32 len) {
    c->bits += (sha_u64)len * 8;
    while (len) {
        sha_u32 take = 64 - c->n;
        sha_u32 i;
        if (take > len) take = len;
        for (i = 0; i < take; i++) c->buf[c->n + i] = p[i];
        c->n += take;
        p += take;
        len -= take;
        if (c->n == 64) {
            sha256_compress(c, c->buf);
            c->n = 0;
        }
    }
}

static void sha256_final(sha256_ctx *c, sha_u8 out[32]) {
    sha_u64 bits = c->bits;
    sha_u8 one = 0x80, zero = 0x00, lenb[8];
    int i;

    sha256_update(c, &one, 1);
    while (c->n != 56) sha256_update(c, &zero, 1);
    for (i = 0; i < 8; i++) lenb[i] = (sha_u8)(bits >> (56 - 8 * i));
    for (i = 0; i < 8; i++) c->buf[c->n++] = lenb[i];
    sha256_compress(c, c->buf);
    c->n = 0;

    for (i = 0; i < 8; i++) {
        out[i * 4] = (sha_u8)(c->h[i] >> 24);
        out[i * 4 + 1] = (sha_u8)(c->h[i] >> 16);
        out[i * 4 + 2] = (sha_u8)(c->h[i] >> 8);
        out[i * 4 + 3] = (sha_u8)c->h[i];
    }
}

#endif /* SHA256_FREESTANDING_H */
