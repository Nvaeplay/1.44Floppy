/* Floppy Quest: Three Wizards vs. the Hacker Man
 *
 * Win32 + GDI. Nothing ships but this .exe; kernel32/user32/gdi32 are already
 * on the machine, so the runtime costs zero floppy bytes.
 *
 * Three verbs, dressed as magic until someone names them honestly:
 *   BOLT  (Spark)  - interrupt a process during the window it leaves open
 *   SIGIL (Aether) - assert a permission where none was granted
 *   DECOY (Loom)   - fork yourself and let the watchers follow the copy
 *
 * The Hacker Man uses all three. He just knows what they are called.
 *
 * All art is fixed-width char rows on purpose: an over-long literal is a
 * compile error (see -Werror=unterminated-string-initialization), not a
 * silently crooked sprite.
 */

#include <windows.h>
#include <math.h>

#define GAME_W  256
#define GAME_H  144
#define SCALE   4
#define TILE    8
/* Sprite cell. Vol.7 art is 16px-grid with ~32px characters, so adopting it
 * means TILE 16 / SPR 32 and the camera below starts scrolling. Nothing else
 * in the renderer hardcodes a sprite size. */
#define SPR_W   16
#define SPR_H   16
#define ROOM_W  32
#define ROOM_H  18
#define ROOMS   4

#define MAX_BOLTS 8
#define MAX_SHOTS 10
#define MAX_ENT   6
#define MAX_SIG   6

#define CD_BOLT   20
#define CD_SIGIL  70
#define CD_DECOY  90
#define SIGIL_LIFE 220
#define DECOY_LIFE 260

/* ------------------------------------------------------------------ audio */
/* Everything is synthesised at runtime. The soundtrack costs zero asset bytes
 * - only the code that generates it. waveOut with CALLBACK_NULL, polled from
 * the game loop, so there is no audio thread and nothing to synchronise. */
#include <mmsystem.h>

#define SR      22050
#define SND_BUF 512
#define SND_N   4
#define VOICES  12      /* arp + bass + two detuned pads + effects headroom */

static HWAVEOUT wo;
static WAVEHDR  whdr[SND_N];
static short    sndbuf[SND_N][SND_BUF];
static int      snd_ok, muted, revealed = 0;

static struct {
    int   live, type, len;          /* type: 0 square 1 noise 2 tri 3 saw */
    float phase, step, amp, decay, nz;
} vo[VOICES];

static unsigned int rng = 2463534242u;

/* There is deliberately no music. The Moog-style bed that used to live here
 * dominated the atmosphere, so it was pulled out entirely; the room is carried
 * by torchlight and effects until the audio direction is revisited. What
 * remains is the voice engine the effects need. */

static void voice(int type, float freq, float amp, float secs) {
    int slot = 0;
    float worst = 1e9f;
    for (int i = 0; i < VOICES; i++) {
        if (!vo[i].live) { slot = i; worst = -1.0f; break; }
        if (vo[i].amp < worst) { worst = vo[i].amp; slot = i; }
    }
    vo[slot].live  = 1;
    vo[slot].type  = type;
    vo[slot].phase = 0.0f;
    vo[slot].step  = freq / (float)SR;
    vo[slot].amp   = amp;
    vo[slot].nz    = 1.0f;
    vo[slot].len   = (int)(secs * SR);
    vo[slot].decay = powf(0.04f, 1.0f / (secs * SR));
}

enum { SFX_BOLT, SFX_ABSORB, SFX_YIELD, SFX_HURT, SFX_SIGIL, SFX_DECOY,
       SFX_GATE, SFX_HIT, SFX_TELL, SFX_STEP, SFX_REVEAL, SFX_WIN };

static void sfx(int k) {
    switch (k) {
    case SFX_BOLT:   voice(0,  720, 0.20f, 0.09f); voice(0, 1080, 0.09f, 0.05f); break;
    case SFX_ABSORB: voice(1,  190, 0.20f, 0.17f); voice(0,  150, 0.13f, 0.13f); break;
    case SFX_YIELD:  voice(2,  523, 0.22f, 0.11f); voice(2,  659, 0.20f, 0.17f);
                     voice(2,  880, 0.19f, 0.28f); break;
    case SFX_HURT:   voice(1,  120, 0.26f, 0.24f); voice(0,  190, 0.18f, 0.20f); break;
    case SFX_SIGIL:  voice(0,  300, 0.18f, 0.10f); voice(2,  450, 0.15f, 0.18f); break;
    case SFX_DECOY:  voice(2,  392, 0.17f, 0.15f); voice(2,  398, 0.17f, 0.20f); break;
    case SFX_GATE:   voice(2,  330, 0.19f, 0.24f); voice(2,  494, 0.17f, 0.32f); break;
    case SFX_HIT:    voice(0,  880, 0.24f, 0.13f); voice(1,  300, 0.18f, 0.15f); break;
    case SFX_TELL:   voice(2, 1046, 0.13f, 0.13f); break;
    case SFX_STEP:   voice(2,  660, 0.16f, 0.13f); voice(2,  990, 0.14f, 0.22f); break;
    case SFX_REVEAL: voice(2,  262, 0.20f, 1.3f);  voice(2,  330, 0.18f, 1.5f);
                     voice(2,  392, 0.16f, 1.7f);  break;
    case SFX_WIN:    voice(2,  523, 0.20f, 0.55f); voice(2,  784, 0.18f, 0.85f); break;
    }
}

static void snd_fill(short *out, int n) {
    for (int i = 0; i < n; i++) {
        float dry = 0.0f;
        for (int v = 0; v < VOICES; v++) {
            if (!vo[v].live) continue;
            float x;
            vo[v].phase += vo[v].step;
            if (vo[v].type == 1) {
                if (vo[v].phase >= 1.0f) {
                    vo[v].phase -= 1.0f;
                    rng = rng * 1664525u + 1013904223u;
                    vo[v].nz = ((rng >> 16) & 1) ? 1.0f : -1.0f;
                }
                x = vo[v].nz;
            } else {
                if (vo[v].phase >= 1.0f) vo[v].phase -= 1.0f;
                x = (vo[v].type == 2)
                    ? 4.0f * (vo[v].phase < 0.5f ? vo[v].phase
                                                 : 1.0f - vo[v].phase) - 1.0f
                  : (vo[v].type == 3)
                    ? 2.0f * vo[v].phase - 1.0f          /* saw */
                    : (vo[v].phase < 0.5f ? 1.0f : -1.0f);
            }
            dry += x * vo[v].amp;
            vo[v].amp *= vo[v].decay;
            if (--vo[v].len <= 0 || vo[v].amp < 0.0015f) vo[v].live = 0;
        }

        float s = dry;
        if (muted) s = 0.0f;
        if (s >  1.0f) s =  1.0f;
        if (s < -1.0f) s = -1.0f;
        out[i] = (short)(s * 17000.0f);
    }
}

static void snd_init(void) {
    WAVEFORMATEX f = {0};
    f.wFormatTag      = WAVE_FORMAT_PCM;
    f.nChannels       = 1;
    f.nSamplesPerSec  = SR;
    f.wBitsPerSample  = 16;
    f.nBlockAlign     = 2;
    f.nAvgBytesPerSec = SR * 2;
    if (waveOutOpen(&wo, WAVE_MAPPER, &f, 0, 0, CALLBACK_NULL) != MMSYSERR_NOERROR)
        return;                                  /* no device: run silent */
    for (int i = 0; i < SND_N; i++) {
        whdr[i].lpData         = (LPSTR)sndbuf[i];
        whdr[i].dwBufferLength = SND_BUF * 2;
        waveOutPrepareHeader(wo, &whdr[i], sizeof(WAVEHDR));
        whdr[i].dwFlags |= WHDR_DONE;
    }
    snd_ok = 1;
}

static void snd_pump(void) {
    if (!snd_ok) return;
    for (int i = 0; i < SND_N; i++) {
        if (!(whdr[i].dwFlags & WHDR_DONE)) continue;
        snd_fill(sndbuf[i], SND_BUF);
        whdr[i].dwFlags &= ~WHDR_DONE;
        whdr[i].dwLoops = 0;
        waveOutWrite(wo, &whdr[i], sizeof(WAVEHDR));
    }
}

/* --------------------------------------------------------------- palettes */
/* Same slots, twice. The world does not change at the reveal - only what you
 * are able to see it as.
 *
 * 0-15   world: stone ramp plus the saturated accents tiles and VFX draw in.
 * 16-31   render-only: bevels, ground shadow, sprite keyline, UI chrome, and
 *         the moss / root / ore / fungus the cave is dressed with.
 * 32-47   the character ramp. Four values per material, kept separate from the
 *         world so a figure never has to be built out of wall colours - that is
 *         what made the old sprites read as part of the masonry. Art rows reach
 *         all forty-eight; see artv(). */
/* Damp cave rather than clean castle: the stone ramp is desaturated blue-green
 * with almost no purple left in it, so moss, root and fungus can sit on top
 * without fighting the masonry for saturation. */
static const unsigned int PAL_MAGIC[48] = {
    0x0d1012, 0x2a3337, 0x333e43, 0x4a575e,   /*  0-3  shadow / stone ramp  */
    0x6b7c82, 0x9fb0b2, 0xf2f5e8, 0x4a7fb5,   /*  4-7  stone light / player */
    0x7fd8f5, 0xa84f7a, 0x1d3524, 0xe8b24a,   /*  8-11 cyan / rose / canopy */
    0x6fbf5a, 0x2f5c38, 0x7a5a3a, 0xe05038,   /* 12-15 greens / wood / red  */
    0x1c2327, 0x2f393e, 0x39454b, 0x54646b,   /* 16-19 floor + wall shading */
    0x121c2e, 0x1d2f4c, 0x2a4468, 0x9dc0e0,   /* 20-23 UI + border          */
    0x040607, 0x0d1512, 0x35563a, 0x568a44,   /* 24-27 outline/shadow/moss  */
    0x46331f, 0x122015, 0x50e0c0, 0xa860e0,   /* 28-31 root/forest/ore/fungus */
    0x18294a, 0x2f5590, 0x4d8ad4, 0x9fd8ff,   /* 32-35 w x y z  robe, blue  */
    0x2e0d14, 0x5e1620, 0x94232c, 0xc4404a,   /* 36-39 A B C D  robe, crimson */
    0x6b4a2e, 0xb08055, 0xe6c69a, 0x3c4a56,   /* 40-43 E F G  skin / H steel */
    0x8496a2, 0xd3dee6, 0x6b4526, 0xa87c46    /* 44-47 I J steel / K L hide */
};
static const unsigned int PAL_TECH[48] = {
    0x000000, 0x02120a, 0x073d1c, 0x0a5c2a,
    0x0e8038, 0x18b04c, 0xd6ffd8, 0x11a34a,
    0x62ffa0, 0xff9020, 0xffc070, 0xffd000,
    0x62ff62, 0x0a3a18, 0x8a4b2a, 0xff3355,
    0x010c06, 0x04220f, 0x063418, 0x0a5c2a,
    0x001208, 0x00240f, 0x00381a, 0x62ffa0,
    0x000000, 0x010a05, 0x0a6b30, 0x11a34a,   /* moss reads as live process */
    0x2a2a12, 0x000804, 0x62ffa0, 0x9cff40,   /* root / void / ore / fungus */
    0x02160a, 0x073d1c, 0x11a34a, 0x62ffa0,   /* blue robe   -> process green */
    0x180000, 0x3a0008, 0x8a0018, 0xff3355,   /* crimson stays: he is a fault */
    0x1a0f06, 0x6b5a2a, 0xf4ffd0, 0x04220f,   /* skin -> amber / steel dark  */
    0x0a5c2a, 0xd6ffd8, 0x2a2a12, 0x8a7a30    /* steel -> phosphor / hide    */
};

/* ------------------------------------------------------------------- font */
/* 5x5 uppercase. space, A-Z, 0-9, then . ! ? - : */
static const char FONT[42][5][6] = {
{".....",".....",".....",".....","....."},
{".###.","#...#","#####","#...#","#...#"}, {"####.","#...#","####.","#...#","####."},
{".###.","#....","#....","#....",".###."}, {"####.","#...#","#...#","#...#","####."},
{"#####","#....","###..","#....","#####"}, {"#####","#....","###..","#....","#...."},
{".###.","#....","#..##","#...#",".###."}, {"#...#","#...#","#####","#...#","#...#"},
{"#####","..#..","..#..","..#..","#####"}, {"....#","....#","....#","#...#",".###."},
{"#...#","#..#.","###..","#..#.","#...#"}, {"#....","#....","#....","#....","#####"},
{"#...#","##.##","#.#.#","#...#","#...#"}, {"#...#","##..#","#.#.#","#..##","#...#"},
{".###.","#...#","#...#","#...#",".###."}, {"####.","#...#","####.","#....","#...."},
{".###.","#...#","#...#","#..#.",".##.#"}, {"####.","#...#","####.","#..#.","#...#"},
{".####","#....",".###.","....#","####."}, {"#####","..#..","..#..","..#..","..#.."},
{"#...#","#...#","#...#","#...#",".###."}, {"#...#","#...#","#...#",".#.#.","..#.."},
{"#...#","#...#","#.#.#","##.##","#...#"}, {"#...#",".#.#.","..#..",".#.#.","#...#"},
{"#...#",".#.#.","..#..","..#..","..#.."}, {"#####","...#.","..#..",".#...","#####"},
{".###.","#..##","#.#.#","##..#",".###."}, {"..#..",".##..","..#..","..#..",".###."},
{".###.","#...#","..##.",".#...","#####"}, {"####.","....#",".###.","....#","####."},
{"#..#.","#..#.","#####","...#.","...#."}, {"#####","#....","####.","....#","####."},
{".###.","#....","####.","#...#",".###."}, {"#####","....#","...#.","..#..","..#.."},
{".###.","#...#",".###.","#...#",".###."}, {".###.","#...#",".####","....#",".###."},
{".....",".....",".....",".....","..#.."}, {"..#..","..#..","..#..",".....","..#.."},
{".###.","#...#","..##.",".....","..#.."}, {".....",".....",".###.",".....","....."},
{".....","..#..",".....","..#..","....."}
};

/* ---------------------------------------------------------------- sprites */
/* '.' transparent, otherwise one character per pixel through artv():
 *
 *   world   6 white   8 cyan   b gold   c/d/a green   e wood   f red
 *           o near-black (hood interiors and eye sockets)   v violet
 *   robe    w x y z    blue,    dark -> rim highlight
 *   robe    A B C D    crimson, dark -> highlight
 *   skin    E F G      dark -> light
 *   steel   H I J      dark -> light
 *   hide    K L        dark -> light
 *
 * House style, applied to everything that moves:
 *   - a hood, helm or heavy brow, so the silhouette reads at 16px with no face
 *   - one held prop breaking the outline - a staff, a lantern, a visor - since
 *     at this size a figure is recognised by what sticks out of it
 *   - light from the upper left: the lit edge is the light value, the far edge
 *     drops two steps, so every figure sits in the light the room is lit by
 *   - eyes are the only saturated thing on a body, which is what makes a
 *     creature look at you in a dark room
 *   - no outline in the art itself; the renderer keylines every sprite, so
 *     drawing one in would double it
 *   - feet below the hem. A robe that reaches the ground floats. */

/* Pointed hood, staff planted on the right, crystal above the silhouette so
 * you can find yourself in a crowded room by the one bright point that moves. */
static const char SPR_WIZ[SPR_H][SPR_W + 1] = {
"......ww.....8..",
".....wxxw...868.",
"....wxyyxw...8..",
"....wxyyyxw..e..",
"....wxoooxw..e..",
"....wE8F8Ew..e..",
"....xEFGFEx..e..",
".....EFFFE...e..",
"...zyyxxxxww.e..",
"...zyxxxxxwwGe..",
"...zyxbbbxww.e..",
"...yyxxxxxww.e..",
"...yyxxxxxww.e..",
"...wyxxxxxww.e..",
"....LL...LL..e..",
"................"
};

/* Hunched, lopsided and low - the opposite silhouette to the hooded figures, so
 * you never have to read its colour to know what it is. The hump sits back and
 * to the right and the head juts forward and left; two horns on a wide
 * symmetric head is a cat, which is what the first three attempts drew. No
 * weapon either: a held blade would make it read as a soldier, and it is not
 * one. */
static const char SPR_BEAST[SPR_H][SPR_W + 1] = {
"................",
".....ccddda.....",
"....ccddddaa....",
"...ccddddddaa...",
"...ccEffEffaa...",
"...ccE6EEE6aa...",
"....cdEEEEaa....",
".....cdddaa.....",
".ccdddddddddaaa.",
"ccdddKddKdddaaaa",
"ccddddKKKKddaaaa",
".ccddddddddaaaa.",
".JccdddddddaaaJ.",
"...ddd...aaa....",
"...KKK...KKK....",
"................"
};

/* A suit of plate bolted to the floor, watching one lane forever. Crest, neck
 * gap and pauldrons wider than the base - without the taper the helm and the
 * body fuse into one rectangle and it reads as furniture. The visor slit is lit
 * from inside; whatever is still in there is not armour. */
static const char SPR_SENTRY[SPR_H][SPR_W + 1] = {
"................",
".......bb.......",
".....HIbbIH.....",
"....HIJJJJIH....",
"....HI8888IH....",
"....HIIIIIIH....",
".....HIIIIH.....",
"..HHHIIIIIIHHH..",
"..HIJIIIIIIJIH..",
"..HIIIIbbIIIIH..",
"...HIIIIIIIIH...",
"....HIIIIIIH....",
"....HIIIIIIH....",
"...HHHHHHHHHH...",
"..HHHHHHHHHHHH..",
"..HHHHHHHHHHHH.."
};

/* A process that resolves to whatever it last saw, and an iris is the cheapest
 * way to draw attention itself. Lens-shaped, not round: a circle with a dot in
 * it is a screen, and the pointed corners are the whole difference between a
 * housing and an eye. */
static const char SPR_WATCHER[SPR_H][SPR_W + 1] = {
"................",
"................",
"................",
"................",
".....HHHHHH.....",
"...HHJJJJJJHH...",
".HHJJJvvvvJJJHH.",
"HJJJvv6oovvJJJJH",
"HJJJvvvoovvvJJJH",
".HHJJJvvvvJJJHH.",
"...HHJJJJJJHH...",
".....HHHHHH.....",
"................",
"................",
"................",
"................"
};

/* Player-scale and hooded, the same build as you - he is not bigger, he just
 * reads better. Where your robe takes the light his swallows it: the hood has
 * no face in it at all, only the two slits, and the only thing on him that is
 * not crimson or shadow is the lantern. Which is not a lantern. */
static const char SPR_HACKER[SPR_H][SPR_W + 1] = {
"................",
"......AAAA......",
".....ABBBBA.....",
"....ABBBBBBA....",
"...ABBooooBBA...",
"..ABooooooooBA..",
"..ABo66oo66oBA..",
"..ABBooooooBBA..",
"..ABBBBooBBBBA..",
".ADDCCCBBA.bbbb.",
".ADDCCCBBA.bccb.",
".ADDbbbBBA.b66b.",
".ADDCCCBBA.b66b.",
".ABCCCCCBA.bccb.",
".A.CC.C..A..bb..",
"................"
};

/* ------------------------------------------------------------------ rooms */
/* # wall  . floor  W ward  G gate  O plate  X exit
 * P player  E beast  T sentry  V watcher  H hacker man                     */
static const char MAPS[ROOMS][ROOM_H][ROOM_W + 1] = {
{   /* 0 - the ward. Force fails; timing works. */
"################################",
"#..............#...............#",
"#..............#...............#",
"#...####.......#...............#",
"#......#.......#......####.....#",
"#......#.......W.........X#....#",
"#......#.......W..........#....#",
"#..........E...#......#####....#",
"#..............#...............#",
"#..............#...............#",
"#..............#...............#",
"#......####....#...............#",
"#.........#....#...............#",
"#.........#....#...............#",
"#..............#...............#",
"#..P...........#...............#",
"#..............#...............#",
"################################"
},
{   /* 1 - the sigil. Weigh the socket, then shield the lane. */
"################################",
"#..............#...............#",
"#..............#...............#",
"#..P...........#...............#",
"#..............#...............#",
"#......O.......#..........T....#",
"#..............#...............#",
"#..............G...............#",
"#..............G...............#",
"#..............#...............#",
"#..............#...............#",
"#..............#..........X....#",
"#..............#...............#",
"#..............#...............#",
"#..............#...............#",
"#..............#...............#",
"#..............#...............#",
"################################"
},
{   /* 2 - the decoy. Two watchers, one gap, one copy of you. */
"################################",
"#..............................#",
"#..P...........................#",
"#..............................#",
"#..............................#",
"#...........V........V.........#",
"#..............................#",
"##############...###############",
"#..............................#",
"#..............................#",
"#..............................#",
"#..............................#",
"#..............X...............#",
"#..............................#",
"#..............................#",
"#..............................#",
"#..............................#",
"################################"
},
{   /* 3 - the confrontation. Everything you learned, at his speed. */
"################################",
"#..............................#",
"#..............H...............#",
"#..............................#",
"#..............................#",
"#.....###..............###.....#",
"#.....###..............###.....#",
"#..............................#",
"#..............................#",
"#..............................#",
"#..............................#",
"#.....###..............###.....#",
"#.....###..............###.....#",
"#..............................#",
"#..............................#",
"#..............P...............#",
"#..............................#",
"################################"
}
};

/* He explains himself briefly, the way people do when they are tired of
 * not being believed. */
static const char *ENDING[] = {
    "YOU READ THE FLARE",
    "SO DID I. LONG AGO",
    "IT IS NOT MAGIC",
    "IT NEVER WAS",
    "IT IS A SYSTEM AND IT IS OLD",
    "YOU KNOW THREE CALLS NOW",
    "THERE ARE THOUSANDS",
    0
};

/* ------------------------------------------------------------------ state */
static unsigned int fb[GAME_W * GAME_H];
static int running = 1, paused = 0, frame = 0;
static int cam_x, cam_y;

static char cur[ROOM_H][ROOM_W + 1];   /* live copy: gates open, wards fall */
static int room = 0, won = 0;

static float px_, py_, spawn_x, spawn_y;
static int face_x = 1, face_y = 0, hurt = 0;
static int cd[3];                      /* bolt, sigil, decoy */

/* Slot 0 is yours. The rest are his - same mechanism, different author. */
static struct { int tx, ty, life, hm; } sig[MAX_SIG];

static float dec_x, dec_y;
static int dec_life;

static int ward_open, ward_hits, gate_open, seen_tell;

static struct { float x, y, vx, vy; int live; } bolt[MAX_BOLTS];
static struct { float x, y, vx, vy; int live; } shot[MAX_SHOTS];
static struct {
    float x, y, sx, sy, vx, dx, dy;
    int type, state, timer, stun, live;
} ent[MAX_ENT];
static int ent_n;

/* Hacker Man */
static float hm_x, hm_y;
static int hm_live, hm_state, hm_timer, hm_hits, hm_phase, hm_miss;
static struct { float x, y; int live; } ph[2];
static int end_line, end_timer;

static char msg[40], msg_alt[40];
static int msg_timer;

/* Dust in the torchlight. Twenty-eight pixels of it, drifting up and swaying,
 * is the cheapest thing in the game that makes a room feel occupied. */
#define MOTES 28
static struct { float x, y, ph; } mote[MOTES];

/* Defined with the rest of the forest, down in the render section. */
static void init_flies(void);
static void update_flies(void);

#define WARD_PERIOD 150
#define WARD_FLARE  26
static int ward_flaring(void) {
    return !ward_open && (frame % WARD_PERIOD) >= (WARD_PERIOD - WARD_FLARE);
}

/* --------------------------------------------------------------- plumbing */
static void set_msg(const char *a, const char *b) {
    int i;
    for (i = 0; i < 39 && a[i]; i++) msg[i] = a[i];
    msg[i] = 0;
    for (i = 0; i < 39 && b && b[i]; i++) msg_alt[i] = b[i];
    msg_alt[i] = 0;
    msg_timer = 200;
}

/* Screen space: UI and chrome, never moves. */
static void putx(int x, int y, int c) {
    if (x >= 0 && y >= 0 && x < GAME_W && y < GAME_H)
        fb[y * GAME_W + x] = revealed ? PAL_TECH[c] : PAL_MAGIC[c];
}

static void boxx(int x, int y, int w, int h, int c) {
    for (int j = 0; j < h; j++)
        for (int i = 0; i < w; i++) putx(x + i, y + j, c);
}

/* World space: everything the camera travels over. At TILE 8 a room is exactly
 * one viewport and the camera is a no-op; at TILE 16 it scrolls. */
static void put(int x, int y, int c) { putx(x - cam_x, y - cam_y, c); }

static void box(int x, int y, int w, int h, int c) {
    for (int j = 0; j < h; j++)
        for (int i = 0; i < w; i++) put(x + i, y + j, c);
}

static void update_cam(void) {
    int rw = ROOM_W * TILE, rh = ROOM_H * TILE;
    if (rw <= GAME_W) cam_x = (rw - GAME_W) / 2;
    else {
        cam_x = (int)px_ - GAME_W / 2;
        if (cam_x < 0) cam_x = 0;
        if (cam_x > rw - GAME_W) cam_x = rw - GAME_W;
    }
    if (rh <= GAME_H) cam_y = (rh - GAME_H) / 2;
    else {
        cam_y = (int)py_ - GAME_H / 2;
        if (cam_y < 0) cam_y = 0;
        if (cam_y > rh - GAME_H) cam_y = rh - GAME_H;
    }
}

/* One character per pixel: '0'-'9' then 'a'-'z' then 'A'-'L' walk palette slots
 * 0 to 47, '.' is transparent. Hex digits alone capped the art at sixteen
 * colours, which is why every old figure was three values of one hue. */
static int artv(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'a' && c <= 'z') return 10 + c - 'a';
    if (c >= 'A' && c <= 'L') return 36 + c - 'A';
    return -1;
}

/* tint >= 0 overrides every opaque pixel - one flash effect for everything. */
static void sprite(const char s[SPR_H][SPR_W + 1], int x, int y, int tint) {
    for (int j = 0; j < SPR_H; j++)
        for (int i = 0; i < SPR_W; i++) {
            int v = artv(s[j][i]);
            if (v >= 0) put(x + i, y + j, tint >= 0 ? tint : v);
        }
}

/* A dark keyline around the silhouette. This one trick does more to move the
 * look from 8-bit flat to 16-bit rounded than any amount of extra colour. */
static void sprite_outline(const char s[SPR_H][SPR_W + 1], int x, int y) {
    for (int j = 0; j < SPR_H; j++)
        for (int i = 0; i < SPR_W; i++) {
            if (artv(s[j][i]) >= 0) continue;
            if ((j > 0        && artv(s[j-1][i]) >= 0) ||
                (j < SPR_H-1  && artv(s[j+1][i]) >= 0) ||
                (i > 0        && artv(s[j][i-1]) >= 0) ||
                (i < SPR_W-1  && artv(s[j][i+1]) >= 0))
                put(x + i, y + j, 24);
        }
}

/* Squashed ellipse under the feet. Grounds the sprite instead of letting it
 * float on the tiles, which is the other half of the 16-bit read. */
static void ground_shadow(int cx, int cy) {
    for (int j = -2; j <= 2; j++)
        for (int i = -6; i <= 6; i++)
            if (i * i * 4 + j * j * 36 <= 148) put(cx + i, cy + j, 25);
}

/* Call sites pass the entity centre, not a corner - so sprite dimensions live
 * in exactly one place. Shadow stays put while the sprite bobs, so the bob
 * reads as a hop. */
static void actor(const char s[SPR_H][SPR_W + 1], float cx, float cy,
                  int tint, int bob) {
    int x = (int)cx - SPR_W / 2, y = (int)cy - SPR_H / 2 - bob;
    ground_shadow((int)cx, (int)cy + SPR_H / 2 - 1);
    sprite_outline(s, x, y);
    sprite(s, x, y, tint);
}

static int glyph(char c) {
    if (c >= 'A' && c <= 'Z') return 1 + (c - 'A');
    if (c >= '0' && c <= '9') return 27 + (c - '0');
    if (c == '.') return 37;
    if (c == '!') return 38;
    if (c == '?') return 39;
    if (c == '-') return 40;
    if (c == ':') return 41;
    return 0;
}

static void text(const char *s, int x, int y, int c) {
    for (int n = 0; s[n]; n++) {
        const char (*g)[6] = FONT[glyph(s[n])];
        for (int j = 0; j < 5; j++)
            for (int i = 0; i < 5; i++)
                if (g[j][i] == '#') putx(x + n * 6 + i, y + j, c);
    }
}

static int text_w(const char *s) {
    int n = 0;
    while (s[n]) n++;
    return n * 6 - 1;
}

/* Drop shadow under type - lifts it off busy tiles the way SNES UI text does. */
static void text_sh(const char *s, int x, int y, int c) {
    text(s, x + 1, y + 1, 24);
    text(s, x, y, c);
}

static void centre(const char *s, int y, int c) {
    text_sh(s, (GAME_W - text_w(s)) / 2, y, c);
}

/* The console-RPG dialogue frame: vertical blue gradient, bright hairline
 * border, corners knocked out so it reads rounded at this scale. */
static void ui_box(int x, int y, int w, int h) {
    for (int j = 0; j < h; j++)
        boxx(x, y + j, w, 1, (j < h / 3) ? 22 : (j < 2 * h / 3) ? 21 : 20);
    boxx(x, y, w, 1, 23);
    boxx(x, y + h - 1, w, 1, 23);
    boxx(x, y, 1, h, 23);
    boxx(x + w - 1, y, 1, h, 23);
    putx(x, y, 20);             putx(x + w - 1, y, 20);
    putx(x, y + h - 1, 20);     putx(x + w - 1, y + h - 1, 20);
}

/* --------------------------------------------------------------- collision */
/* Set only while the player walks. Your own sigil holds what you aimed it at,
 * not you: you stand half inside the tile you assert, and without this the
 * verb the room teaches pins you in place until it expires. His sigils
 * (slots 1+) still pen you - that is what makes them his. */
static int self_pass;

static int solid(float x, float y) {
    int tx = (int)(x / TILE), ty = (int)(y / TILE);
    if (tx < 0 || ty < 0 || tx >= ROOM_W || ty >= ROOM_H) return 1;
    for (int i = self_pass; i < MAX_SIG; i++)
        if (sig[i].life > 0 && sig[i].tx == tx && sig[i].ty == ty) return 1;
    char c = cur[ty][tx];
    if (c == '#') return 1;
    if (c == 'W' && !ward_open) return 1;
    if (c == 'G' && !gate_open) return 1;
    return 0;
}

/* 8x8 box - exactly one tile, so a two-tile gap is comfortably passable. */
static int blocked(float x, float y) {
    return solid(x - 4, y - 4) || solid(x + 3, y - 4)
        || solid(x - 4, y + 3) || solid(x + 3, y + 3);
}

/* Corner assist: if you push into the lip of a gap, slide toward the opening
 * instead of just stopping. Without this a two-tile door has a nine-pixel
 * entry window and reads as "the door will not let me in". */
static void move(float *x, float *y, float dx, float dy) {
    if (dx != 0) {
        if (!blocked(*x + dx, *y)) *x += dx;
        else for (int n = 1; n <= 4; n++) {
            if (!blocked(*x + dx, *y - n)) { *y -= 1; break; }
            if (!blocked(*x + dx, *y + n)) { *y += 1; break; }
        }
    }
    if (dy != 0) {
        if (!blocked(*x, *y + dy)) *y += dy;
        else for (int n = 1; n <= 4; n++) {
            if (!blocked(*x - n, *y + dy)) { *x -= 1; break; }
            if (!blocked(*x + n, *y + dy)) { *x += 1; break; }
        }
    }
}

/* ------------------------------------------------------------------- rooms */
static int verb_count(void) { return room + 1 > 3 ? 3 : room + 1; }

static void load_room(void) {
    ent_n = 0;
    ward_open = ward_hits = gate_open = 0;
    dec_life = 0;
    hm_live = hm_state = hm_timer = hm_hits = hm_phase = hm_miss = 0;
    ph[0].live = ph[1].live = 0;
    cd[0] = cd[1] = cd[2] = 0;
    hurt = 0;
    for (int i = 0; i < MAX_SIG; i++) sig[i].life = 0;
    for (int i = 0; i < MAX_BOLTS; i++) bolt[i].live = 0;
    for (int i = 0; i < MAX_SHOTS; i++) shot[i].live = 0;

    for (int j = 0; j < ROOM_H; j++) {
        for (int i = 0; i < ROOM_W; i++) {
            char c = MAPS[room][j][i];
            cur[j][i] = c;
            float cx = i * TILE + 4, cy = j * TILE + 4;
            if (c == 'P') { spawn_x = cx; spawn_y = cy; }
            if (c == 'H') { hm_x = cx; hm_y = cy; hm_live = 1; hm_timer = 90; }
            if ((c == 'E' || c == 'T' || c == 'V') && ent_n < MAX_ENT) {
                ent[ent_n].x = ent[ent_n].sx = cx;
                ent[ent_n].y = ent[ent_n].sy = cy;
                ent[ent_n].type = (c == 'E') ? 0 : (c == 'T') ? 1 : 2;
                ent[ent_n].vx = 0.55f;
                ent[ent_n].state = ent[ent_n].timer = ent[ent_n].stun = 0;
                ent[ent_n].live = 1;
                ent_n++;
            }
        }
        cur[j][ROOM_W] = 0;
    }
    px_ = spawn_x; py_ = spawn_y;

    for (int i = 0; i < MOTES; i++) {
        rng = rng * 1664525u + 1013904223u;
        mote[i].x = (float)(rng % (unsigned)(ROOM_W * TILE));
        rng = rng * 1664525u + 1013904223u;
        mote[i].y = (float)(rng % (unsigned)(ROOM_H * TILE));
        rng = rng * 1664525u + 1013904223u;
        mote[i].ph = (float)(rng & 255) * 0.0245f;
    }
    init_flies();

    if (room == 0) set_msg("THE WARD BARS THE WAY", 0);
    if (room == 1) set_msg("AETHER GRANTS SIGIL - PRESS X", 0);
    if (room == 2) set_msg("LOOM GRANTS DECOY - PRESS C", 0);
    if (room == 3) set_msg("HE USES YOUR OWN THREE", 0);
}

/* Soft fail: reset the attempt, not just the player. Respawning into the
 * middle of an ongoing chase is a death you cannot answer. */
static void hurt_player(const char *why) {
    if (hurt) return;
    px_ = spawn_x; py_ = spawn_y;
    hurt = 14;
    sfx(SFX_HURT);
    for (int e = 0; e < ent_n; e++) {
        ent[e].x = ent[e].sx; ent[e].y = ent[e].sy;
        ent[e].state = ent[e].timer = ent[e].stun = 0;
    }
    for (int i = 0; i < MAX_SHOTS; i++) shot[i].live = 0;
    set_msg(why, 0);
}

/* -------------------------------------------------------------------- keys */
/* Fed by WM_KEYDOWN/WM_KEYUP, so focus is handled for us and we never snoop
 * keys belonging to another window. */
static unsigned char down[256], prev[256];
static int held(int vk)    { return down[vk]; }
static int pressed(int vk) { return down[vk] && !prev[vk]; }

/* ------------------------------------------------------------------ update */
/* One source of truth for where a sigil lands, so the preview the player sees
 * and the tile they actually get can never disagree. */
static int sigil_target(int *tx, int *ty) {
    *tx = (int)((px_ + face_x * TILE) / TILE);
    *ty = (int)((py_ + face_y * TILE) / TILE);
    return *tx > 0 && *ty > 0 && *tx < ROOM_W - 1 && *ty < ROOM_H - 1
        && cur[*ty][*tx] != '#';
}

static void fire_bolt(void) {
    for (int i = 0; i < MAX_BOLTS; i++)
        if (!bolt[i].live) {
            bolt[i].live = 1;
            bolt[i].x = px_; bolt[i].y = py_;
            bolt[i].vx = face_x * 3.4f; bolt[i].vy = face_y * 3.4f;
            sfx(SFX_BOLT);
            return;
        }
}

static void enemy_shot(float x, float y, float vx, float vy) {
    for (int i = 0; i < MAX_SHOTS; i++)
        if (!shot[i].live) {
            shot[i].live = 1;
            shot[i].x = x; shot[i].y = y;
            shot[i].vx = vx; shot[i].vy = vy;
            return;
        }
}

static void hit_ward(void) {
    if (ward_flaring()) {
        ward_open = 1;
        sfx(SFX_YIELD);
        set_msg("THE WARD YIELDS", "ACCESS GRANTED");
    } else {
        sfx(SFX_ABSORB);
        ward_hits++;
        if (ward_hits == 1)      set_msg("THE WARD DRINKS YOUR BOLT", 0);
        else if (ward_hits == 3) set_msg("FORCE IS NOT THE ANSWER", 0);
        else if (ward_hits >= 5 && seen_tell)
            set_msg("IT FLARES LIKE THE BEAST DOES", 0);
        else                     set_msg("ABSORBED.", 0);
    }
}

static void update_player(void) {
    float dx = 0, dy = 0;
    if (held(VK_LEFT)  || held('A')) dx -= 1;
    if (held(VK_RIGHT) || held('D')) dx += 1;
    if (held(VK_UP)    || held('W')) dy -= 1;
    if (held(VK_DOWN)  || held('S')) dy += 1;
    if (dx || dy) {
        if (dx && dy) { dx *= 0.7f; dy *= 0.7f; }
        face_x = dx > 0 ? 1 : (dx < 0 ? -1 : 0);
        face_y = dy > 0 ? 1 : (dy < 0 ? -1 : 0);
        if (face_x && face_y) face_y = 0;
        self_pass = 1;
        move(&px_, &py_, dx * 1.25f, dy * 1.25f);
        self_pass = 0;
    }

    if ((pressed(VK_SPACE) || pressed('Z')) && !cd[0]) {
        fire_bolt(); cd[0] = CD_BOLT;
    }
    if (pressed('X') && verb_count() >= 2 && !cd[1]) {
        /* Assert a block on the tile you face. It is not yours. It holds. */
        int tx, ty;
        if (sigil_target(&tx, &ty)) {
            sig[0].tx = tx; sig[0].ty = ty;
            sig[0].life = SIGIL_LIFE; sig[0].hm = 0;
            cd[1] = CD_SIGIL;
            sfx(SFX_SIGIL);
        }
    }
    if (pressed('C') && verb_count() >= 3 && !cd[2]) {
        dec_x = px_; dec_y = py_; dec_life = DECOY_LIFE;
        cd[2] = CD_DECOY;
        sfx(SFX_DECOY);
    }
}

static void begin_reveal(void) {
    revealed = 1;
    sfx(SFX_REVEAL);
    hm_state = 4;
    end_line = 0; end_timer = 0;
    ph[0].live = ph[1].live = 0;
    for (int i = 0; i < MAX_SHOTS; i++) shot[i].live = 0;
    for (int i = 1; i < MAX_SIG; i++) sig[i].life = 0;
}

static void update_bolts(void) {
    for (int i = 0; i < MAX_BOLTS; i++) {
        if (!bolt[i].live) continue;
        bolt[i].x += bolt[i].vx;
        bolt[i].y += bolt[i].vy;

        int tx = (int)(bolt[i].x / TILE), ty = (int)(bolt[i].y / TILE);
        if (tx >= 0 && ty >= 0 && tx < ROOM_W && ty < ROOM_H
            && cur[ty][tx] == 'W' && !ward_open) {
            bolt[i].live = 0; hit_ward(); continue;
        }

        /* Phantoms eat bolts and tell you nothing. That is their whole job. */
        for (int k = 0; k < 2; k++) {
            if (!ph[k].live) continue;
            float bx = bolt[i].x - ph[k].x, by = bolt[i].y - ph[k].y;
            if (bx > -9 && bx < 9 && by > -9 && by < 9) {
                bolt[i].live = 0; ph[k].live = 0;
                set_msg("A COPY. NOT HIM", 0);
                break;
            }
        }
        if (!bolt[i].live) continue;

        /* He is only open mid-call. Interrupt him, or nothing happens. */
        if (hm_live && hm_state != 4) {
            float bx = bolt[i].x - hm_x, by = bolt[i].y - hm_y;
            /* Mid-call he is a wider target: being open should feel open. */
            float rad = (hm_state == 1) ? 11.0f : 9.0f;
            if (bx > -rad && bx < rad && by > -rad && by < rad) {
                bolt[i].live = 0;
                if (hm_state == 1) {
                    hm_hits++;
                    hm_state = 0; hm_timer = 80;
                    sfx(SFX_HIT);
                    if (hm_hits >= 3) { begin_reveal(); return; }
                    set_msg(hm_hits == 1 ? "YOU INTERRUPTED HIM"
                                         : "AGAIN. HE FELT THAT", 0);
                } else {
                    /* Escalate like the ward does: the room taught this for
                     * three stages, but say it out loud if it is not landing. */
                    hm_miss++;
                    if (hm_miss == 4)      set_msg("HE IS ONLY OPEN MID-CALL", 0);
                    else if (hm_miss == 8) set_msg("STRIKE HIM WHEN HE FLARES", 0);
                    else                   set_msg("HE IS NOT LISTENING", 0);
                }
                continue;
            }
        }

        for (int e = 0; e < ent_n; e++) {
            if (!ent[e].live) continue;
            float bx = bolt[i].x - ent[e].x, by = bolt[i].y - ent[e].y;
            if (bx > -8 && bx < 8 && by > -8 && by < 8) {
                bolt[i].live = 0;
                ent[e].stun = 110; ent[e].state = 0;
                sfx(SFX_HIT);
                set_msg("INTERRUPTED", 0);
                break;
            }
        }
        if (bolt[i].live && solid(bolt[i].x, bolt[i].y)) bolt[i].live = 0;
    }
}

static void update_shots(void) {
    for (int i = 0; i < MAX_SHOTS; i++) {
        if (!shot[i].live) continue;
        shot[i].x += shot[i].vx;
        shot[i].y += shot[i].vy;
        if (solid(shot[i].x, shot[i].y)) { shot[i].live = 0; continue; }
        float sx = shot[i].x - px_, sy = shot[i].y - py_;
        if (sx > -5 && sx < 5 && sy > -5 && sy < 5) {
            shot[i].live = 0;
            hurt_player(revealed ? "PROCESS TERMINATED" : "THE LANE IS WATCHED");
        }
    }
}

/* He does not have new powers. He has your three, and he is faster. */
static void update_hacker(void) {
    if (!hm_live || hm_state == 4) return;

    /* He only drifts between calls. Mid-call he is committed and still - the
     * flare has to be a target you can actually answer. */
    if (hm_state == 0) hm_x += sinf(frame * 0.02f) * 0.4f;

    if (hm_x < 26) hm_x = 26;
    if (hm_x > GAME_W - 26) hm_x = GAME_W - 26;

    if (hm_state == 0) {                       /* between calls */
        if (--hm_timer <= 0) {
            hm_state = 1; hm_timer = 46;
            sfx(SFX_TELL);
            ph[0].live = ph[1].live = 0;       /* copies do not outlive a call */
        }
    } else if (hm_state == 1) {                /* the tell - he is open here */
        if (--hm_timer <= 0) {
            hm_state = 2; hm_timer = 26;
            float tx = px_ - hm_x, ty = py_ - hm_y;
            float len = sqrtf(tx * tx + ty * ty);
            if (len < 1) len = 1;

            if (hm_phase == 0) {               /* INTERRUPT - a bolt spread */
                for (int k = -1; k <= 1; k++)
                    enemy_shot(hm_x, hm_y,
                               (tx / len) * 2.3f + k * 0.55f,
                               (ty / len) * 2.3f - k * 0.55f);
                set_msg("HE CALLS INTERRUPT", "INTERRUPT");
            } else if (hm_phase == 1) {        /* PERMISSION - penning you in */
                /* Bars either side, never overhead: he takes away where you
                 * can stand, not where you can shoot. A wall across the lane
                 * would just make him invulnerable. */
                int ptx = (int)(px_ / TILE), pty = (int)(py_ / TILE);
                int n = 1;
                for (int side = -2; side <= 2; side += 4)
                    for (int dy = -1; dy <= 0; dy++) {
                        int txx = ptx + side, tyy = pty + dy;
                        if (txx < 1 || txx > ROOM_W - 2) continue;
                        if (tyy < 1 || tyy > ROOM_H - 2) continue;
                        if (cur[tyy][txx] == '#' || n >= MAX_SIG) continue;
                        sig[n].tx = txx; sig[n].ty = tyy;
                        /* Must expire before his next tell, or the pen simply
                         * deletes your chance to answer it. */
                        sig[n].life = 60; sig[n].hm = 1;
                        n++;
                    }
                set_msg("HE ASSERTS A SIGIL", "PERMISSION GRANTED");
            } else {                           /* FORK - which one is he? */
                float slot[3] = { hm_x - 48, hm_x, hm_x + 48 };
                int real = frame % 3, n = 0;
                for (int k = 0; k < 3; k++) {
                    if (k == real) continue;
                    ph[n].x = slot[k]; ph[n].y = hm_y; ph[n].live = 1; n++;
                }
                hm_x = slot[real];
                set_msg("HE SPLITS IN THREE", "FORK");
            }
            hm_phase = (hm_phase + 1) % 3;
        }
    } else {                                   /* recover */
        if (--hm_timer <= 0) { hm_state = 0; hm_timer = 78 - hm_hits * 14; }
    }
}

static void update_ents(void) {
    /* Everything hunts the decoy first - that is the whole point of it. */
    float tgtx = dec_life > 0 ? dec_x : px_;
    float tgty = dec_life > 0 ? dec_y : py_;

    for (int e = 0; e < ent_n; e++) {
        if (!ent[e].live) continue;
        if (ent[e].stun > 0) { ent[e].stun--; continue; }

        if (ent[e].type == 1) {                     /* sentry - fires down */
            if (++ent[e].timer >= 105) {
                ent[e].timer = 0;
                enemy_shot(ent[e].x, ent[e].y + 8, 0, 2.2f);
            }
            continue;
        }

        float tx = tgtx - ent[e].x, ty = tgty - ent[e].y;
        float d2 = tx * tx + ty * ty;

        if (ent[e].type == 2) {                     /* watcher - slow homing */
            float len = sqrtf(d2 > 1 ? d2 : 1);
            move(&ent[e].x, &ent[e].y, tx / len * 0.8f, ty / len * 0.8f);
            continue;
        }

        if (ent[e].state == 0) {                    /* beast: patrol */
            if (blocked(ent[e].x + ent[e].vx, ent[e].y)) ent[e].vx = -ent[e].vx;
            else ent[e].x += ent[e].vx;
            if (d2 < 70 * 70) {
                ent[e].state = 1; ent[e].timer = 30;
                float len = sqrtf(d2 > 1 ? d2 : 1);
                ent[e].dx = tx / len; ent[e].dy = ty / len;
                if (!seen_tell) {
                    seen_tell = 1;
                    set_msg("IT FLARES BEFORE IT MOVES", 0);
                }
            }
        } else if (ent[e].state == 1) {             /* the tell */
            if (--ent[e].timer <= 0) { ent[e].state = 2; ent[e].timer = 42; }
        } else if (ent[e].state == 2) {             /* charge */
            move(&ent[e].x, &ent[e].y, ent[e].dx * 2.6f, ent[e].dy * 2.6f);
            if (--ent[e].timer <= 0) { ent[e].state = 3; ent[e].timer = 40; }
        } else {                                    /* recover */
            if (--ent[e].timer <= 0) ent[e].state = 0;
        }
    }
}

static void update(void) {
    frame++;
    /* Ahead of every early return: the dust keeps moving through the ending,
     * which is most of why the ending does not read as a freeze. */
    for (int i = 0; i < MOTES; i++) {
        mote[i].y -= 0.09f;
        if (mote[i].y < 0.0f) mote[i].y += ROOM_H * TILE;
    }
    update_flies();
    if (msg_timer > 0) msg_timer--;
    if (hurt > 0) hurt--;
    for (int i = 0; i < 3; i++) if (cd[i] > 0) cd[i]--;
    for (int i = 0; i < MAX_SIG; i++) if (sig[i].life > 0) sig[i].life--;
    if (dec_life > 0) dec_life--;
    if (won) return;

    /* The ending is a cutscene: the room stops, he talks, then it is over. */
    if (hm_state == 4) {
        if (++end_timer >= 150) {
            end_timer = 0;
            if (ENDING[++end_line] == 0) { won = 1; end_line--; sfx(SFX_WIN); }
            else sfx(SFX_STEP);
        }
        return;
    }

    update_player();
    update_bolts();
    if (hm_state == 4) return;      /* the last bolt landed */
    update_hacker();
    update_ents();
    update_shots();

    /* A sigil is heavy enough to hold a socket. So are you, but you cannot be
     * in two places - which is the lesson. */
    static int gate_prev;
    gate_open = 0;
    if (sig[0].life > 0 && cur[sig[0].ty][sig[0].tx] == 'O') gate_open = 1;
    {
        int ptx = (int)(px_ / TILE), pty = (int)(py_ / TILE);
        if (ptx >= 0 && pty >= 0 && ptx < ROOM_W && pty < ROOM_H
            && cur[pty][ptx] == 'O') gate_open = 1;
    }
    if (gate_open && !gate_prev) sfx(SFX_GATE);
    gate_prev = gate_open;

    for (int e = 0; e < ent_n; e++) {
        if (!ent[e].live || ent[e].stun > 0) continue;
        float cx = px_ - ent[e].x, cy = py_ - ent[e].y;
        if (cx > -11 && cx < 11 && cy > -11 && cy < 11)
            hurt_player(ent[e].type == 2 ? "IT RESOLVED TO YOU"
                                         : "THE BEAST IS FASTER");
    }

    int tx = (int)(px_ / TILE), ty = (int)(py_ / TILE);
    if (tx >= 0 && ty >= 0 && tx < ROOM_W && ty < ROOM_H && cur[ty][tx] == 'X') {
        if (room + 1 < ROOMS) { sfx(SFX_STEP); room++; load_room(); }
        else { won = 1; sfx(SFX_WIN); }
    }
}

/* ------------------------------------------------------------------ grain */
/* Deterministic per-tile noise. The same tile always looks the same, so the
 * room has texture without a single byte of tile data - the alternative was a
 * hand-authored variant sheet, which is exactly the kind of weight that does
 * not fit on a floppy. */
static unsigned int thash(int x, int y) {
    unsigned int h = (unsigned int)(x * 374761393 + y * 668265263);
    h = (h ^ (h >> 13)) * 1274126177u;
    return h ^ (h >> 16);
}

/* The outer ring is not masonry at all - it is where the dungeon stops and the
 * forest starts. Everything else is cave. */
static int is_edge(int tx, int ty) {
    return tx == 0 || ty == 0 || tx == ROOM_W - 1 || ty == ROOM_H - 1;
}

static int wall_at(int tx, int ty) {
    return tx < 0 || ty < 0 || tx >= ROOM_W || ty >= ROOM_H
        || cur[ty][tx] == '#';
}

/* Does this wall tile have a face a room can actually see? */
static int wall_faced(int tx, int ty) {
    return !wall_at(tx, ty + 1) || !wall_at(tx, ty - 1)
        || !wall_at(tx - 1, ty) || !wall_at(tx + 1, ty);
}

/* A torch goes on a visible wall face, scattered by the hash so placement is
 * stable across frames and across a reload. Never on the forest ring - nobody
 * hung a bracket out there. */
static int is_torch(int tx, int ty) {
    if (cur[ty][tx] != '#' || is_edge(tx, ty)) return 0;
    return (thash(tx, ty) & 7) == 0 && wall_faced(tx, ty);
}

/* Glowing ore and cave fungus. Rarer than torches and, unlike them, allowed
 * deep inside a rock mass where no one could have placed anything. */
static int is_ore(int tx, int ty) {
    if (cur[ty][tx] != '#' || is_edge(tx, ty)) return 0;
    unsigned int h = thash(tx, ty);
    return (h & 7) != 0 && ((h >> 3) & 15) == 3;
}

/* ------------------------------------------------------------------- rock */
/* Cave first, masonry second. The tile is filled with mottled rock, its crest
 * is given a ragged per-column height so no run of wall has a ruler-straight
 * top, and only the tiles that actually face a room get the worked-stone
 * courses - so the dungeon reads as something cut into a cavern rather than
 * built out of identical bricks. */
static void draw_rock(int tx, int ty, int x, int y, unsigned int h) {
    int open_up = !wall_at(tx, ty - 1), open_dn = !wall_at(tx, ty + 1);
    int open_l  = !wall_at(tx - 1, ty), open_r  = !wall_at(tx + 1, ty);
    int buried  = !(open_up || open_dn || open_l || open_r);

    /* Mottled body: two shades interleaved by a per-pixel hash, so the rock
     * has grain instead of being a swatch. Buried rock is darker - you are
     * looking at the inside of a mass, not at a lit face. */
    for (int j = 0; j < TILE; j++)
        for (int i = 0; i < TILE; i++) {
            unsigned int p = thash(tx * 8 + i, ty * 8 + j);
            /* Five shades, not three. A narrow spread reads as poured
             * concrete; the occasional bright grain and dark pit is what
             * makes it rock. */
            int k = (int)(p & 7);
            int c = buried ? ((p & 3) ? 16 : 0)
                  : (k < 4) ? 18 : (k < 6) ? 2 : (k == 6) ? 3 : 1;
            put(x + i, y + j, c);
        }

    /* Ragged crest where rock meets open air above. */
    if (open_up)
        for (int i = 0; i < TILE; i++) {
            int d = (int)((h >> (i * 2)) & 3);
            if (d == 3) d = 1;
            box(x + i, y, 1, 1 + d, 19);
            if (d == 0) put(x + i, y + 1, 4);
        }
    if (open_l)  box(x, y, 1, TILE, 3);
    if (open_r)  box(x + TILE - 1, y, 1, TILE, 0);

    /* Worked courses, but only on a face and only sometimes: the builders did
     * not dress every surface they found. */
    if (!buried && (h & 3) != 0 && (ty & 1) == 0)
        for (int i = 0; i < TILE; i++)
            if (((h >> (i + 4)) & 3) != 0) put(x + i, y + TILE / 2, 1);

    /* Damp streaks running down a face, and pitting. */
    if (open_dn && (h & 7) < 3) {
        int sx = 1 + (int)((h >> 9) & 5);
        for (int j = 2; j < TILE - 1; j++) put(x + sx, y + j, 1);
    }
    put(x + 1 + (int)((h >> 2) & 5), y + 2 + (int)((h >> 5) & 4), 0);

    /* A crack, one face in eight, in one of four directions. */
    if (!buried && (h & 7) == 2) {
        int cx = 2 + (int)((h >> 17) & 3), cy = 1 + (int)((h >> 19) & 3);
        int dx = (h & 0x100000u) ? 1 : -1, dy = (h & 0x200000u) ? 1 : -1;
        put(x + cx, y + cy, 0);
        put(x + cx + dx, y + cy + dy, 0);
        put(x + cx + dx, y + cy + dy * 2, 0);
        put(x + cx + dx * 2, y + cy + dy * 2, 0);
    }

    /* Moss gathers on the damp lower lip of a face, and creeps up a little. */
    if (open_dn) {
        for (int i = 0; i < TILE; i++) {
            unsigned int p = thash(tx * 8 + i, ty * 97 + 11);
            if ((p & 3) == 0) continue;
            put(x + i, y + TILE - 1, (p & 4) ? 26 : 27);
            if ((p & 24) == 0) put(x + i, y + TILE - 2, 26);
        }
        /* A root, hanging where the moss is thickest. */
        if ((h & 15) == 6) {
            int rx = 1 + (int)((h >> 21) & 5);
            for (int j = TILE - 1; j >= 2; j--) {
                put(x + rx, y + j, 28);
                if ((j & 3) == 0 && rx > 1) rx--;
            }
        }
    }

    /* Ore, or a fungus cluster. Both glow; both are older than the dungeon. */
    if (is_ore(tx, ty)) {
        int ox = 2 + (int)((h >> 11) & 3), oy = 2 + (int)((h >> 13) & 3);
        int fungus = (h & 0x40000u) != 0;
        put(x + ox,     y + oy,     fungus ? 31 : 30);
        put(x + ox + 1, y + oy,     fungus ? 31 : 30);
        put(x + ox,     y + oy + 1, fungus ? 31 : 30);
        put(x + ox + 1, y + oy + 1, 6);
        if (!fungus) put(x + ox + 2, y + oy + 2, 30);
        else         put(x + ox - 1, y + oy + 1, 31);
    }
}

static void draw_torch(int x, int y, unsigned int h) {
    int f = (frame / 5 + (int)(h & 7)) & 3;         /* per-torch flicker phase */
    box(x + 3, y + 6, 2, 2, 27);                    /* bracket */
    put(x + 3, y + 5, 14);
    box(x + 3, y + 3, 2, 2, 11);                    /* core */
    put(x + 3 + (f & 1), y + 2, 6);                 /* stays inside the tile */
    if (f != 2) put(x + 4 - (f & 1), y + 1, 15);
}

/* ----------------------------------------------------------------- forest */
/* Past the outer ring the dungeon stops and something older starts. The band
 * is only eight pixels deep, so depth has to be sold with value: every pixel
 * is shaded by how far it sits from the room, falling to black at the screen
 * edge, with canopy blobs breaking the silhouette. */
static void draw_forest(int tx, int ty, int x, int y, unsigned int h) {
    for (int j = 0; j < TILE; j++)
        for (int i = 0; i < TILE; i++) {
            int d = 99;                            /* distance back to the room */
            if (ty == 0)            { int q = TILE - 1 - j; if (q < d) d = q; }
            if (ty == ROOM_H - 1)   { int q = j;            if (q < d) d = q; }
            if (tx == 0)            { int q = TILE - 1 - i; if (q < d) d = q; }
            if (tx == ROOM_W - 1)   { int q = i;            if (q < d) d = q; }
            /* Ragged the depth per column (or per row on the sides), or the
             * treeline is a rectangle of green and reads as a picture frame
             * instead of as somewhere the room stops. */
            d += (int)(thash((tx * 8 + i) * 7, (ty * 8 + j) * 0 + 991) & 3) - 1;
            if (tx == 0 || tx == ROOM_W - 1)
                d += (int)(thash(773, ty * 8 + j) & 3) - 1;
            if (d < 0) d = 0;
            if (d > 7) d = 7;

            unsigned int p = thash(tx * 8 + i, ty * 8 + j);
            /* Canopy closes as it goes back: readable green at the treeline,
             * nothing at all by the screen edge. */
            int c = (d <= 1) ? 10 : (d <= 3) ? 29 : (d <= 5) ? 25 : 24;
            /* Foliage clumps, and a slow rustle: which pixels belong to a
             * clump flips on its own timer, so the treeline is never still. */
            unsigned int sway = (unsigned)(frame / 37) + (p >> 8);
            if (d <= 2 && ((p ^ (sway & 1)) & 7) == 0) c = 13;
            else if (d <= 4 && (p & 15) == 3)          c = 10;
            put(x + i, y + j, c);
        }
    /* A trunk, occasionally, close in where there is contrast to see it. */
    if ((h & 7) == 3) {
        int trx = 2 + (int)((h >> 4) & 3);
        for (int j = 0; j < TILE; j++) {
            int d = (ty == 0) ? TILE - 1 - j : (ty == ROOM_H - 1) ? j : 3;
            if (d <= 4) put(x + trx, y + j, 28);
        }
    }
}

/* Fireflies live in the forest band and are drawn after the light pass, so
 * they stay bright against the canopy the way a real one does. */
#define FLIES 26
#define FLYBAND 13.0f            /* how far off the treeline one will stray */
static struct {
    float x, y, vx, vy;
    unsigned char hue, ph, side;  /* side: 0 top 1 bottom 2 left 3 right */
} fly[FLIES];

static const unsigned int FLYCOL[8] = {
    0x8affd0, 0xffe66a, 0x9ad6ff, 0xc79bff,
    0x6affa0, 0xff9ad0, 0xa0ffe8, 0xffc48a
};

/* Anchor of the band a fly belongs to: the middle of its edge tile. */
static float fly_home(int side) {
    return (side == 0 || side == 2) ? TILE * 0.5f
         : (side == 1) ? (ROOM_H - 0.5f) * TILE : (ROOM_W - 0.5f) * TILE;
}

static void init_flies(void) {
    for (int i = 0; i < FLIES; i++) {
        rng = rng * 1664525u + 1013904223u;
        int side = (i % 4 == 3) ? (int)(2 + (rng & 1))   /* a quarter on the
                                                          * sides, which are
                                                          * much shorter */
                                : (int)(rng & 1);
        fly[i].side = (unsigned char)side;
        rng = rng * 1664525u + 1013904223u;
        if (side < 2) {
            fly[i].x = (float)(rng % (unsigned)(ROOM_W * TILE));
            fly[i].y = fly_home(side) + (float)((rng >> 9) % 17) - 8.0f;
        } else {
            fly[i].y = (float)(rng % (unsigned)(ROOM_H * TILE));
            fly[i].x = fly_home(side) + (float)((rng >> 9) % 17) - 8.0f;
        }
        rng = rng * 1664525u + 1013904223u;
        fly[i].vx  = ((int)(rng & 31) - 15) * 0.008f;
        fly[i].vy  = ((int)((rng >> 5) & 31) - 15) * 0.006f;
        fly[i].hue = (unsigned char)(rng >> 11);
        fly[i].ph  = (unsigned char)(rng >> 19);
    }
}

static void update_flies(void) {
    for (int i = 0; i < FLIES; i++) {
        fly[i].x += fly[i].vx + sinf(frame * 0.021f + fly[i].ph) * 0.10f;
        fly[i].y += fly[i].vy + sinf(frame * 0.017f + fly[i].ph * 2.0f) * 0.07f;

        /* Tethered to their own stretch of treeline. Left to drift freely they
         * wander into the middle of the room and stop reading as forest. */
        float home = fly_home(fly[i].side);
        if (fly[i].side < 2) {
            if (fly[i].y < home - FLYBAND) { fly[i].y = home - FLYBAND; fly[i].vy = -fly[i].vy; }
            if (fly[i].y > home + FLYBAND) { fly[i].y = home + FLYBAND; fly[i].vy = -fly[i].vy; }
            if (fly[i].x < -2.0f)                  fly[i].x = ROOM_W * TILE + 1.0f;
            if (fly[i].x > ROOM_W * TILE + 2.0f)   fly[i].x = -1.0f;
        } else {
            if (fly[i].x < home - FLYBAND) { fly[i].x = home - FLYBAND; fly[i].vx = -fly[i].vx; }
            if (fly[i].x > home + FLYBAND) { fly[i].x = home + FLYBAND; fly[i].vx = -fly[i].vx; }
            if (fly[i].y < -2.0f)                  fly[i].y = ROOM_H * TILE + 1.0f;
            if (fly[i].y > ROOM_H * TILE + 2.0f)   fly[i].y = -1.0f;
        }
    }
}

static void draw_flies(void) {
    for (int i = 0; i < FLIES; i++) {
        /* Colour drifts slowly through the table, so no two are the same for
         * long and none of them is a fixed dot of paint. */
        int k = ((fly[i].hue + frame / 90) & 7);
        int b = (int)(140 + 115 * sinf(frame * 0.05f + fly[i].ph * 0.7f));
        if (b < 0) continue;                     /* it blinked out */
        if (b > 255) b = 255;
        unsigned int col = FLYCOL[k];
        int r = (((col >> 16) & 255) * b) >> 8;
        int g = (((col >>  8) & 255) * b) >> 8;
        int bl = (( col        & 255) * b) >> 8;
        int sx = (int)fly[i].x - cam_x, sy = (int)fly[i].y - cam_y;
        if (sx < 0 || sy < 0 || sx >= GAME_W || sy >= GAME_H) continue;
        fb[sy * GAME_W + sx] = ((unsigned)r << 16) | ((unsigned)g << 8)
                             | (unsigned)bl;
    }
}

/* ------------------------------------------------------------------ light */
/* Lights are accumulated into a 4x4-block map and then multiplied over the
 * finished world. Blocks keep it cheap; at this pixel scale the stepping in a
 * torch pool reads as deliberate dither rather than as an artefact. */
#define LB 4
#define LW (GAME_W / LB)
#define LH (GAME_H / LB)
/* lmap scales what is already on screen; the three tint maps are added on top,
 * so a light can have a colour of its own. Torchlight is warm, ore is teal and
 * fungus is violet, and none of that is possible with a single brightness. */
static unsigned char lmap[LH][LW], tr[LH][LW], tg[LH][LW], tb[LH][LW];

/* Torches are gathered before the player and the enemies, so an overflow drops
 * exactly the lights that matter. Measured worst room is 10, so 40 is four
 * times the headroom it needs and there is nothing here to tune. */
#define MAX_LIT 40
static struct { float x, y, r, i, cr, cg, cb; } lit[MAX_LIT];
static int lit_n;

static void add_light(float x, float y, float r, float i,
                      float cr, float cg, float cb) {
    if (lit_n < MAX_LIT) {
        lit[lit_n].x = x;  lit[lit_n].y = y;  lit[lit_n].r = r;
        lit[lit_n].i = i;
        lit[lit_n].cr = cr; lit[lit_n].cg = cg; lit[lit_n].cb = cb;
        lit_n++;
    }
}

static void gather_lights(void) {
    lit_n = 0;
    for (int ty = 0; ty < ROOM_H; ty++)
        for (int tx = 0; tx < ROOM_W; tx++) {
            if (cur[ty][tx] != '#') continue;
            unsigned int h = thash(tx, ty);
            if (is_torch(tx, ty)) {
                /* Flicker is per torch, so the room never pulses as one. */
                float fl = 0.86f + 0.14f * sinf(frame * 0.21f + (float)(h & 15));
                add_light(tx * TILE + 4.0f, ty * TILE + 7.0f, 54.0f,
                          126.0f * fl, 58.0f * fl, 26.0f * fl, 0.0f);
            } else if (is_ore(tx, ty)) {
                /* Cold and steady - the opposite of fire, which is the point:
                 * the minerals were here before anyone built anything. */
                float g = 0.80f + 0.20f * sinf(frame * 0.035f + (float)(h & 7));
                if (h & 0x40000u)
                    add_light(tx * TILE + 4.0f, ty * TILE + 4.0f, 30.0f,
                              38.0f * g, 40.0f * g, 4.0f * g, 54.0f * g);
                else
                    add_light(tx * TILE + 4.0f, ty * TILE + 4.0f, 30.0f,
                              38.0f * g, 2.0f * g, 46.0f * g, 40.0f * g);
            }
        }

    if (!won) add_light(px_, py_, 40.0f, 56.0f, 10.0f, 8.0f, 0.0f);

    /* A living thing carries just enough light to be read by. Without this the
     * beast crosses an unlit corner as a dark smear and you cannot see the
     * charge coming, which makes the room unfair rather than dark. The tint is
     * whatever is glowing on the face: a beast's eyes, a sentry's visor. */
    for (int e = 0; e < ent_n; e++) {
        if (!ent[e].live) continue;
        if (ent[e].type == 0)
            add_light(ent[e].x, ent[e].y, 26.0f, 34.0f, 30.0f, 6.0f, 0.0f);
        else
            add_light(ent[e].x, ent[e].y, 22.0f, 26.0f, 0.0f, 16.0f, 26.0f);
    }

    for (int i = 0; i < MAX_BOLTS; i++)                   /* a bolt is a light */
        if (bolt[i].live)
            add_light(bolt[i].x, bolt[i].y, 26.0f, 92.0f, 0.0f, 26.0f, 40.0f);
    for (int i = 0; i < MAX_SHOTS; i++)
        if (shot[i].live)
            add_light(shot[i].x, shot[i].y, 22.0f, 70.0f, 40.0f, 22.0f, 0.0f);

    for (int ty = 0; ty < ROOM_H; ty++)
        for (int tx = 0; tx < ROOM_W; tx++) {
            if (cur[ty][tx] == 'X')
                add_light(tx * TILE + 4.0f, ty * TILE + 4.0f, 34.0f,
                          66.0f + 20.0f * sinf(frame * 0.09f), 0.0f, 34.0f, 12.0f);
            else if (cur[ty][tx] == 'W' && !ward_open && ward_flaring())
                add_light(tx * TILE + 4.0f, ty * TILE + 4.0f, 46.0f, 114.0f,
                          40.0f, 30.0f, 0.0f);
        }

    /* The lantern. Green, in a world that has no green light in it until the
     * palette turns over - and his copies carry one too, because a light only
     * the real one has would hand you the answer the flare is there to make you
     * earn. */
    if (hm_live) {
        add_light(hm_x + 5.0f, hm_y + 4.0f, 28.0f, 40.0f, 0.0f, 34.0f, 10.0f);
        for (int k = 0; k < 2; k++)
            if (ph[k].live)
                add_light(ph[k].x + 5.0f, ph[k].y + 4.0f, 28.0f, 40.0f,
                          0.0f, 34.0f, 10.0f);
    }
    if (hm_live && hm_state == 1)          /* his tell throws light too */
        add_light(hm_x, hm_y, 58.0f, 116.0f, 30.0f, 0.0f, 30.0f);
}

/* How much of the way from a light to a point is masonry, in quarters. Four
 * samples is enough at this scale and it is what turns flat room-wide glow
 * into architecture: a torch now lights its own chamber and not the one
 * through the wall. The ends are skipped so a torch does not shadow itself
 * against the wall it is mounted on. */
static int occluded(float x0, float y0, float x1, float y1) {
    int n = 0;
    for (int s = 1; s <= 4; s++) {
        float t = s * 0.2f;
        int tx = (int)((x0 + (x1 - x0) * t) / TILE);
        int ty = (int)((y0 + (y1 - y0) * t) / TILE);
        if (tx < 0 || ty < 0 || tx >= ROOM_W || ty >= ROOM_H) continue;
        if (cur[ty][tx] == '#') n++;
    }
    return n;
}

static void build_light(void) {
    /* Once you can read the system there is nothing left to be dim about: the
     * reveal floods the room and the torches stop mattering. */
    float amb = revealed ? 208.0f : 112.0f;
    for (int by = 0; by < LH; by++)
        for (int bx = 0; bx < LW; bx++) {
            float wx = cam_x + bx * LB + LB * 0.5f;
            float wy = cam_y + by * LB + LB * 0.5f;
            /* A block inside masonry takes light unoccluded - otherwise a wall
             * shadows its own lit face and every room gets a black outline. */
            int wtx = (int)(wx / TILE), wty = (int)(wy / TILE);
            int inwall = wtx >= 0 && wty >= 0 && wtx < ROOM_W && wty < ROOM_H
                      && cur[wty][wtx] == '#';
            float l = amb, ar = 0.0f, ag = 0.0f, ab = 0.0f;
            /* No torch reaches the treeline, and the vignette lands hardest
             * exactly there. Without its own light the forest is a black
             * frame rather than a place, so give it a cold sky of its own. */
            if (wtx >= 0 && wty >= 0 && wtx < ROOM_W && wty < ROOM_H
                && is_edge(wtx, wty)) {
                l += 78.0f;
                ag += 14.0f; ab += 8.0f;
            }
            for (int k = 0; k < lit_n; k++) {
                float dx = wx - lit[k].x, dy = wy - lit[k].y;
                float d2 = dx * dx + dy * dy, r2 = lit[k].r * lit[k].r;
                if (d2 >= r2) continue;
                float f = 1.0f - d2 / r2;
                f *= f;
                if (!inwall)
                    f *= (4 - occluded(lit[k].x, lit[k].y, wx, wy)) * 0.25f;
                l  += lit[k].i  * f;
                ar += lit[k].cr * f;
                ag += lit[k].cg * f;
                ab += lit[k].cb * f;
            }
            /* A little vignette. Screen space, not world space - it is a
             * camera effect, so it must not slide when the room scrolls. */
            float vx = (bx - LW * 0.5f) / (LW * 0.5f);
            float vy = (by - LH * 0.5f) / (LH * 0.5f);
            l *= 1.0f - 0.20f * (vx * vx + vy * vy);

            lmap[by][bx] = (unsigned char)(l  > 255.0f ? 255.0f : l);
            tr[by][bx]   = (unsigned char)(ar > 255.0f ? 255.0f : ar);
            tg[by][bx]   = (unsigned char)(ag > 255.0f ? 255.0f : ag);
            tb[by][bx]   = (unsigned char)(ab > 255.0f ? 255.0f : ab);
        }
}

static void apply_light(void) {
    for (int y = 0; y < GAME_H; y++) {
        const unsigned char *lr = lmap[y / LB];
        const unsigned char *ur = tr[y / LB], *ug = tg[y / LB], *ub = tb[y / LB];
        unsigned int *row = fb + y * GAME_W;
        for (int x = 0; x < GAME_W; x++) {
            unsigned int c = row[x];
            int L = lr[x / LB], bx = x / LB;
            int r = (int)(((c >> 16) & 255) * L) >> 8;
            int g = (int)(((c >>  8) & 255) * L) >> 8;
            int b = (int)(( c        & 255) * L) >> 8;
            /* Tint is added, not multiplied, so a coloured light reads on dark
             * stone. Kept shallow - lean on it and everything turns sepia. */
            r += ur[bx] >> 2;  g += ug[bx] >> 2;  b += ub[bx] >> 2;
            if (r > 255) r = 255;
            if (g > 255) g = 255;
            if (b > 255) b = 255;
            row[x] = ((unsigned int)r << 16) | ((unsigned int)g << 8)
                   |  (unsigned int)b;
        }
    }
}

/* ------------------------------------------------------------------ render */
static void draw_room(void) {
    /* Only the tiles the camera can see. No-op at TILE 8, matters at 16. */
    int x0 = cam_x / TILE, x1 = (cam_x + GAME_W) / TILE + 1;
    int y0 = cam_y / TILE, y1 = (cam_y + GAME_H) / TILE + 1;
    if (x0 < 0) x0 = 0;  if (x1 > ROOM_W) x1 = ROOM_W;
    if (y0 < 0) y0 = 0;  if (y1 > ROOM_H) y1 = ROOM_H;

    for (int ty = y0; ty < y1; ty++)
        for (int tx = x0; tx < x1; tx++) {
            int x = tx * TILE, y = ty * TILE;
            char c = cur[ty][tx];
            unsigned int h = thash(tx, ty);
            if (c == '#') {
                if (is_edge(tx, ty)) { draw_forest(tx, ty, x, y, h); continue; }
                draw_rock(tx, ty, x, y, h);
                if (revealed) {
                    /* The runes were always hex. Nobody had read them. */
                    if (((tx * 5 + ty * 3) & 3) == 0) {
                        char hx[2];
                        hx[0] = "0123456789ABCDEF"[(tx * 7 + ty * 13) & 15];
                        hx[1] = 0;
                        text(hx, x + 2, y + 2, 4);
                    }
                }
                if (is_torch(tx, ty)) draw_torch(x, y, h);
                continue;
            }
            /* Cave bed with slabs laid over it. Grain first so no part of the
             * floor is ever a flat wash - it is most of the screen, and a flat
             * floor is what made the room read as a grid. */
            {
                /* Which slabs are lighter is picked by hash, not by parity.
                 * A strict checkerboard at this scale reads as wallpaper. */
                int slab = (int)(thash(tx >> 1, ty >> 1) & 1);
                for (int j = 0; j < TILE; j++)
                    for (int i = 0; i < TILE; i++) {
                        unsigned int p = thash(tx * 8 + i + 4096, ty * 8 + j);
                        /* Most pixels are one value and only a few stray, or
                         * the grain stops reading as stone and starts
                         * reading as television static. */
                        int k = (int)(p & 7);
                        int c = slab ? ((k < 5) ? 17 : (k < 7) ? 1  : 18)
                                     : ((k < 5) ? 1  : (k < 7) ? 16 : 17);
                        put(x + i, y + j, c);
                    }
            }
            if ((tx & 1) == 0) box(x, y, 1, TILE, 16);      /* slab joints */
            if ((ty & 1) == 0) box(x, y, TILE, 1, 16);

            /* A damp patch, and a pebble catching the light. */
            if ((h & 7) == 2)
                box(x + 1 + ((h >> 13) & 3), y + 2 + ((h >> 15) & 3), 3, 2, 0);
            if ((h & 15) == 9) put(x + ((h >> 7) & 7), y + ((h >> 10) & 7), 4);

            /* A hairline crack on one stone in thirty-two, in one of four
             * directions. All of them running the same way read as a texture
             * artefact rather than as masonry. */
            if ((h & 31) == 5) {
                int cx = 2 + ((h >> 17) & 3), cy = 2 + ((h >> 19) & 3);
                int dx = (h & 0x100000u) ? 1 : -1;
                int dy = (h & 0x200000u) ? 1 : -1;
                put(x + cx,          y + cy,      0);
                put(x + cx + dx,     y + cy + dy, 0);
                put(x + cx + dx * 2, y + cy + dy, 0);
            }

            /* Moss creeps out of the joints where the floor meets rock. It is
             * what ties the two surfaces together instead of leaving a hard
             * seam between them. */
            for (int i = 0; i < TILE; i++) {
                unsigned int p = thash(tx * 8 + i, ty * 8 + 555);
                if (wall_at(tx, ty - 1) && (p & 3) == 0)
                    put(x + i, y + (int)((p >> 2) & 1), 26);
                if (wall_at(tx, ty + 1) && (p & 12) == 0)
                    put(x + i, y + TILE - 1 - (int)((p >> 4) & 1), 26);
                if (wall_at(tx - 1, ty) && (p & 48) == 0)
                    put(x + (int)((p >> 6) & 1), y + i, 26);
                if (wall_at(tx + 1, ty) && (p & 192) == 0)
                    put(x + TILE - 1 - (int)((p >> 8) & 1), y + i, 26);
            }

            /* The three interactive objects are all the same idea: a brass
             * fitting somebody installed, set into stone that was already here.
             * Built from boxes rather than art rows so they cost no bytes and
             * inherit the reveal palette for free. */
            if (c == 'X') {
                /* A well, not a door. The teal is ore colour - whatever this
                 * is, it is older than the people who framed it in brass. */
                box(x + 2, y,     4, TILE, 11);         /* octagonal ring     */
                box(x,     y + 2, TILE, 4, 11);
                box(x + 1, y + 1, 6, 6, 11);
                box(x + 2, y + 1, 4, 6, 24);            /* carve the recess   */
                box(x + 1, y + 2, 6, 4, 24);
                box(x + 2, y + 2, 4, 4, 30);
                box(x + 3, y + 3, 2, 2, ((frame / 7) & 3) ? 30 : 8);
            } else if (c == 'O') {
                /* A socket. Something heavy belongs here; it lights when it
                 * has it. Four studs, because a plate that is not bolted down
                 * reads as a painted rectangle. */
                box(x, y, TILE, TILE, 24);
                box(x + 1, y + 1, 6, 6, gate_open ? 13 : 2);
                box(x + 2, y + 2, 4, 4, gate_open ? 12 : 1);
                if (gate_open) box(x + 3, y + 3, 2, 2, 6);
                put(x + 1, y + 1, 11); put(x + 6, y + 1, 11);
                put(x + 1, y + 6, 11); put(x + 6, y + 6, 11);
            } else if (c == 'G' && !gate_open) {
                /* Portcullis: iron bars with something running between them.
                 * Bars stay put and the gaps sweep, so it reads as powered
                 * rather than as a moving wall. */
                for (int i = 0; i < TILE; i++) {
                    int rail = (i & 3) == 1 || (i & 3) == 2;
                    for (int j = 0; j < TILE; j++)
                        put(x + i, y + j,
                            rail ? (((i & 3) == 1) ? 19 : 17)
                                 : (((y + j + frame / 3) & 7) < 2 ? 8 : 20));
                }
            }
        }
}

static void draw_ward(void) {
    if (ward_open) return;
    for (int ty = 0; ty < ROOM_H; ty++)
        for (int tx = 0; tx < ROOM_W; tx++) {
            if (cur[ty][tx] != 'W') continue;
            int x = tx * TILE, y = ty * TILE, flare = ward_flaring();
            /* Strung on brass posts, so it reads as a thing that was hung
             * across the corridor rather than a colour painted over it. */
            box(x, y, 1, TILE, 28);
            box(x + TILE - 1, y, 1, TILE, 28);
            for (int j = 0; j < TILE; j++) {
                int c = flare ? 6 : 11;
                /* Sealed: a slow gold weave. Flaring: white and porous. */
                if (!flare && ((y + j + frame / 3) & 3) == 0) c = 5;
                if (flare && ((y + j + frame) & 1) == 0) c = 8;
                box(x + 1, y + j, TILE - 2, 1, c);
            }
            put(x, y, 11); put(x + TILE - 1, y, 11);
            put(x, y + TILE - 1, 11); put(x + TILE - 1, y + TILE - 1, 11);
        }
}

static void draw_hud(void) {
    if (msg_timer > 0 && hm_state != 4) {
        const char *s = msg;
        int c = 6;
        /* The reveal, in miniature: the honest word shows for a few frames. */
        if (msg_alt[0] && (msg_timer / 4) % 3 == 0) { s = msg_alt; c = 8; }
        int w = text_w(s);
        ui_box((GAME_W - w) / 2 - 5, GAME_H - 17, w + 10, 13);
        centre(s, GAME_H - 13, c);
    }

    /* Verb bar: one box per unlocked verb, lit when the cast is ready. */
    static const char KEYS[3][2] = { "Z", "X", "C" };
    static const int  HUE[3]     = { 8, 11, 12 };
    int n = verb_count();
    ui_box(2, 2, 6 + n * 9, 13);
    for (int i = 0; i < n; i++)
        boxx(4 + i * 9, 4, 7, 7, cd[i] ? 3 : HUE[i]);
    for (int i = 0; i < n; i++)
        text(KEYS[i], 5 + i * 9, 5, cd[i] ? 4 : 0);

    /* His remaining composure. */
    if (hm_live && hm_state != 4)
        for (int i = 0; i < 3; i++)
            boxx(GAME_W - 10 - i * 7, 4, 5, 7, i < hm_hits ? 3 : 9);
}

static void render(void) {
    update_cam();
    draw_room();
    draw_ward();

    /* Where the sigil would land. A placement verb has to show its target or
     * it is guesswork. */
    if (verb_count() >= 2 && !cd[1] && !won && hm_state != 4) {
        int tx, ty;
        if (sigil_target(&tx, &ty)) {
            int x = tx * TILE, y = ty * TILE, c = (frame & 8) ? 11 : 4;
            box(x, y, TILE, 1, c);
            box(x, y + TILE - 1, TILE, 1, c);
            box(x, y, 1, TILE, c);
            box(x + TILE - 1, y, 1, TILE, c);
        }
    }

    for (int i = 0; i < MAX_SIG; i++) {
        if (sig[i].life <= 0) continue;
        int x = sig[i].tx * TILE, y = sig[i].ty * TILE;
        int dim = sig[i].life < 50 && (frame & 4);
        box(x, y, TILE, TILE, sig[i].hm ? 9 : (dim ? 3 : 11));
        box(x + 2, y + 2, TILE - 4, TILE - 4, dim ? 4 : 6);
    }

    if (dec_life > 0)
        actor(SPR_WIZ, dec_x, dec_y,
              (dec_life < 60 && (frame & 4)) ? 2 : 4, 0);

    for (int e = 0; e < ent_n; e++) {
        if (!ent[e].live) continue;
        int tint = -1;
        if (ent[e].stun > 0)         tint = ((frame / 4) & 1) ? 4 : -1;
        else if (ent[e].state == 1)  tint = 6;      /* the tell */
        const char (*s)[SPR_W + 1] = ent[e].type == 0 ? SPR_BEAST
                                   : ent[e].type == 1 ? SPR_SENTRY : SPR_WATCHER;
        actor(s, ent[e].x, ent[e].y, tint, 0);
    }

    /* He flares exactly like everything else does. That is the point - and it
     * is how you pick him out of his own copies, because they never do. */
    if (hm_live) {
        for (int k = 0; k < 2; k++)
            if (ph[k].live) actor(SPR_HACKER, ph[k].x, ph[k].y, -1, 0);
        actor(SPR_HACKER, hm_x, hm_y, hm_state == 1 ? 6 : -1, 0);
    }

    for (int i = 0; i < MAX_SHOTS; i++)
        if (shot[i].live) {
            int x = (int)shot[i].x, y = (int)shot[i].y;
            box(x - 2, y - 2, 4, 4, 11);
            put(x - 1, y - 1, 6);
        }

    for (int i = 0; i < MAX_BOLTS; i++)
        if (bolt[i].live) {
            int x = (int)bolt[i].x, y = (int)bolt[i].y;
            box(x - 1, y - 2, 2, 5, 8);
            box(x - 2, y - 1, 5, 2, 8);
            put(x, y, 6);
        }

    if (!won) {
        /* Player bobs while walking - motion without a second frame of art. */
        int bob = (held(VK_LEFT) || held(VK_RIGHT) || held(VK_UP)
                || held(VK_DOWN) || held('A') || held('D') || held('W')
                || held('S')) ? ((frame / 6) & 1) : 0;
        actor(SPR_WIZ, px_, py_, hurt && (frame & 1) ? 15 : -1, bob);

        /* Facing focus - one orb instead of four directional sprite sets. */
        box((int)px_ - 1 + face_x * 9, (int)py_ - 1 + face_y * 9, 3, 3,
            cd[0] ? 4 : 8);
    }

    for (int i = 0; i < MOTES; i++) {
        int mx = (int)(mote[i].x + sinf(frame * 0.013f + mote[i].ph) * 5.0f);
        put(mx, (int)mote[i].y, ((i + frame / 24) & 3) ? 4 : 5);
    }

    /* Everything above is the world, so it gets lit. Everything below is UI
     * and has to stay legible. */
    gather_lights();
    build_light();
    apply_light();

    /* Fireflies are their own light source, so they go on after the pass. */
    draw_flies();

    draw_hud();

    if (hm_state == 4 && !won) {
        ui_box(8, 94, GAME_W - 16, 19);
        centre(ENDING[end_line], 101, 8);
    }

    if (won) {
        ui_box(20, 40, GAME_W - 40, 64);
        centre("THE ACADEMY WILL CALL IT MAGIC", 48, 8);
        centre("YOU HAVE READ THE SOURCE", 60, 6);
        centre("MANA IS POWER", 74, 5);
        centre("A WARD IS A RULE", 82, 5);
        centre("A FAMILIAR IS A PROCESS", 90, 5);
    }
    if (paused) {
        ui_box(96, 62, 64, 20);
        centre("PAUSED", 69, 6);
    }
}

/* --------------------------------------------------------------- snd dump */
#ifdef SND_DUMP
/* Not shipped. Renders the synth to a wav so the audio can be inspected
 * without a speaker: build with -DSND_DUMP. */
#include <stdio.h>
#define DUMP_SEC 40             /* long enough to hear one filter arc */
static short dump[SR * DUMP_SEC];
int main(void) {
    int n = SR * DUMP_SEC, at = 0, mi = 0;
    static const int when[12] = { 200, 11000, 22000, 33000, 44000, 55000,
                                  66000, 77000, 88000, 99000, 110000, 143000 };
    while (at < n) {
        int c = (at + 256 <= n) ? 256 : n - at;
        while (mi < 12 && when[mi] <= at) { sfx(mi); mi++; }
        snd_fill(dump + at, c);
        at += c;
    }
    int data = n * 2, riff = 36 + data, fl = 16, rate = SR, bps = SR * 2;
    short one = 1, ch = 1, al = 2, bits = 16;
    FILE *f = fopen("snd_dump.wav", "wb");
    if (!f) return 1;
    fwrite("RIFF", 1, 4, f); fwrite(&riff, 4, 1, f); fwrite("WAVE", 1, 4, f);
    fwrite("fmt ", 1, 4, f); fwrite(&fl, 4, 1, f);
    fwrite(&one, 2, 1, f);  fwrite(&ch, 2, 1, f);
    fwrite(&rate, 4, 1, f); fwrite(&bps, 4, 1, f);
    fwrite(&al, 2, 1, f);   fwrite(&bits, 2, 1, f);
    fwrite("data", 1, 4, f); fwrite(&data, 4, 1, f);
    fwrite(dump, 2, n, f);
    fclose(f);
    return 0;
}
#endif

/* -------------------------------------------------------------------- win32 */
static LRESULT CALLBACK wndproc(HWND w, UINT m, WPARAM wp, LPARAM lp)
{
    if (m == WM_CLOSE || m == WM_DESTROY) { running = 0; return 0; }
    if (m == WM_KEYDOWN && wp < 256) { down[wp] = 1; return 0; }
    if (m == WM_KEYUP   && wp < 256) { down[wp] = 0; return 0; }
    if (m == WM_KILLFOCUS) { for (int i = 0; i < 256; i++) down[i] = 0; return 0; }
    return DefWindowProcW(w, m, wp, lp);
}

#ifndef SND_DUMP
int WINAPI WinMain(HINSTANCE inst, HINSTANCE prev_inst, LPSTR cmd, int show)
{
    WNDCLASSW wc = {0};
    wc.lpfnWndProc   = wndproc;
    wc.hInstance     = inst;
    /* IDC_ARROW resolves to the ANSI macro under this libc, and the value is a
     * bare ordinal either way - so name the wide one rather than mismatch. */
    wc.hCursor       = LoadCursorW(0, MAKEINTRESOURCEW(32512));
    wc.lpszClassName = L"fq";
    RegisterClassW(&wc);

    RECT r = { 0, 0, GAME_W * SCALE, GAME_H * SCALE };
    AdjustWindowRect(&r, WS_OVERLAPPEDWINDOW, 0);
    HWND wnd = CreateWindowW(L"fq", L"Floppy Quest",
        WS_OVERLAPPEDWINDOW | WS_VISIBLE, CW_USEDEFAULT, CW_USEDEFAULT,
        r.right - r.left, r.bottom - r.top, 0, 0, inst, 0);

    BITMAPINFO bmi = {0};
    bmi.bmiHeader.biSize        = sizeof(bmi.bmiHeader);
    bmi.bmiHeader.biWidth       = GAME_W;
    bmi.bmiHeader.biHeight      = -GAME_H;
    bmi.bmiHeader.biPlanes      = 1;
    bmi.bmiHeader.biBitCount    = 32;
    bmi.bmiHeader.biCompression = BI_RGB;

    HDC dc = GetDC(wnd);
    snd_init();
    load_room();

    while (running) {
        snd_pump();
        for (int i = 0; i < 256; i++) prev[i] = down[i];

        MSG m;
        while (PeekMessageW(&m, 0, 0, 0, PM_REMOVE)) {
            TranslateMessage(&m);
            DispatchMessageW(&m);
        }

        if (pressed(VK_ESCAPE)) running = 0;
        if (pressed('P'))       paused = !paused;
        if (pressed('M'))       muted = !muted;
        if (pressed('R'))       { won = 0; revealed = 0; load_room(); }

        /* The world runs even unfocused - a frozen screen reads as a crash. */
        if (!paused) update();

        render();

        RECT cr;
        GetClientRect(wnd, &cr);
        int s = cr.right / GAME_W;
        if (cr.bottom / GAME_H < s) s = cr.bottom / GAME_H;
        if (s < 1) s = 1;
        int dw = GAME_W * s, dh = GAME_H * s;
        int ox = (cr.right - dw) / 2, oy = (cr.bottom - dh) / 2;

        PatBlt(dc, 0, 0, cr.right, cr.bottom, BLACKNESS);
        SetStretchBltMode(dc, COLORONCOLOR);
        StretchDIBits(dc, ox, oy, dw, dh, 0, 0, GAME_W, GAME_H,
                      fb, &bmi, DIB_RGB_COLORS, SRCCOPY);

        Sleep(16);
    }
    if (snd_ok) waveOutReset(wo);
    return 0;
}
#endif
