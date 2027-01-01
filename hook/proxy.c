/* itabler2.dll proxy for H&D Deluxe (no exe modification):
 *  - forwards _CreateTable@0 to itabler2_orig.dll
 *  - hooks hde.exe wide-text layout so the Chinese (wide) text matches the
 *    narrow (English bitmap font) layout that the menus were designed for.
 *
 *  Background (hde.exe 1.51, imagebase 0x400000, no ASLR):
 *   - narrow text coordinates: x normalized by 1920, y normalized by 1440
 *   - wide text (C_wide_text, ctor 0x48faa0) draws at pixel = norm*1920 for BOTH
 *     axes, and the ctor multiplies the size by 0.8  -> wide text is drawn
 *     ~25% too big and 1/3 too low vs the original English layout.
 *   - the mouse hit-test (C_menu_base::UpdateMouseMovement 0x460fe0) compares the
 *     mouse normalized by 1440 against the control rect, which is filled by
 *     C_menu_control_text::UpdateExtent (0x45dc50) from C_text::GetExtent ->
 *     C_wide_text::GetExtent (0x490950), i.e. from the text's own bounding box.
 *
 *  Hooks:
 *   1. C_poly_text::CreateText (0x48d280) [trampoline hook]
 *        wide calls only: size *= scale, y = y*yscale + dy
 *        (scale<1 shrinks the font, yscale=0.75 converts y from the 1920 space
 *         to the 1440 space used by the narrow layout/mouse)
 *   2. C_wide_text::SetPos (0x4908b0) [trampoline hook]
 *        y = y*yscale + dy  (SetActive/SetClicked reposition text directly)
 *   3. C_wide_text::GetExtent (0x490950) [full replacement]
 *        returns the same box as the original but with y0 and height scaled by
 *        gy (default 1/yscale = 1.3333) so the hit-test rect matches the drawn
 *        glyph box in mouse space.
 *
 *  Config: itabler2.ini next to the DLL
 *       scale=0.72      font size multiplier for wide text
 *       yscale=0.75     y coordinate space conversion (1920 -> 1440)
 *       dy=0.0          extra y offset (normalized units)
 *       gy=0            hit-test rect y scale, 0 = auto (1/yscale)
 *       hook=1          master switch
 *       log=0           1 = write hook_log.txt (debug)
 *  NOTE: no file I/O inside DllMain (loader lock); config is read lazily on the
 *  first hook call.
 */
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define BASE_ADDR        0x400000u
#define CREATETEXT_VA    0x48d280u
#define CREATETEXT_LEN   7          /* sub esp,0x50 ; mov al,[esp+0x6c] */
#define WIDESETPOS_VA    0x4908b0u
#define WIDESETPOS_LEN   8          /* push esi ; mov esi,[ecx+8] ; mov eax,[esp+8] */
#define WIDEGETEXT_VA    0x490950u
#define IAT_CREATEFONTA  0x4e7024u   /* hde.exe IAT slot for GDI32!CreateFontA */
#define IAT_TEXTOUTW     0x4e7048u   /* hde.exe IAT slot for GDI32!TextOutW */
#define WIDEGETEXT_LEN   7          /* mov eax,[ecx+8] ; mov ecx,[esp+4] */

static HMODULE g_orig;
typedef void* (__stdcall *CreateTable_t)(void);
static CreateTable_t g_create_table;

__declspec(dllexport) void* __stdcall CreateTable(void)
{
    if (!g_orig) {
        g_orig = LoadLibraryA("itabler2_orig.dll");
        if (g_orig) g_create_table = (CreateTable_t)GetProcAddress(g_orig, "_CreateTable@0");
    }
    return g_create_table ? g_create_table() : NULL;
}

void* g_tramp = NULL;
void* g_tramp_sp = NULL;

static int   g_cfg_done = 0;
static float g_k = 1.0f;
static float g_dy = 0.0f;
static float g_ys = 1.0f;
static float g_gy = 0.0f;       /* 0 = auto: 1/yscale */
static char  g_font[64] = "";
static int   g_fcharset = 134;
static int   g_log = 0;
static int   g_hook = 1;
static HANDLE g_logfile = INVALID_HANDLE_VALUE;
static int   g_logcount = 0;

static void load_cfg(void)
{
    char path[MAX_PATH], buf[512];
    HMODULE self = NULL;
    char *p;
    DWORD n = 0;
    BOOL ok;
    HANDLE h;
    if (g_cfg_done) return;
    g_cfg_done = 1;
    {
        MEMORY_BASIC_INFORMATION mbi;
        if (VirtualQuery((void*)&load_cfg, &mbi, sizeof(mbi)))
            self = (HMODULE)mbi.AllocationBase;
    }
    GetModuleFileNameA(self, path, sizeof(path));
    p = strrchr(path, '\\');
    if (p) strcpy(p + 1, "itabler2.ini");
    h = CreateFileA(path, GENERIC_READ, FILE_SHARE_READ, NULL, OPEN_EXISTING, 0, NULL);
    if (h != INVALID_HANDLE_VALUE) {
        ok = ReadFile(h, buf, sizeof(buf) - 1, &n, NULL);
        CloseHandle(h);
        if (ok && n < sizeof(buf)) {
            buf[n] = 0;
            if ((p = strstr(buf, "scale=")) != NULL) g_k = (float)atof(p + 6);
            if ((p = strstr(buf, "dy=")) != NULL) g_dy = (float)atof(p + 3);
            if ((p = strstr(buf, "yscale=")) != NULL) g_ys = (float)atof(p + 7);
            if ((p = strstr(buf, "gy=")) != NULL) g_gy = (float)atof(p + 3);
            if ((p = strstr(buf, "font=")) != NULL) { int i = 0; while (p[5+i] && p[5+i] != '\r' && p[5+i] != '\n' && i < 63) { g_font[i] = p[5+i]; i++; } g_font[i] = 0; }
            if ((p = strstr(buf, "fcharset=")) != NULL) g_fcharset = atoi(p + 9);
            if ((p = strstr(buf, "log=")) != NULL) g_log = atoi(p + 4);
            if ((p = strstr(buf, "hook=")) != NULL) g_hook = atoi(p + 5);
        }
    }
    if (g_gy == 0.0f) g_gy = (g_ys > 0.0f) ? (1.0f / g_ys) : 1.0f;
}

static void log_line(const char* s)
{
    DWORD w;
    if (g_logfile == INVALID_HANDLE_VALUE) {
        g_logfile = CreateFileA("D:\\Games\\_dev\\hdd-deluxe-chs\\out\\hook_log.txt",
                                FILE_APPEND_DATA, FILE_SHARE_READ | FILE_SHARE_WRITE,
                                NULL, OPEN_ALWAYS, FILE_ATTRIBUTE_NORMAL, NULL);
    }
    if (g_logfile != INVALID_HANDLE_VALUE) WriteFile(g_logfile, s, (DWORD)strlen(s), &w, NULL);
}

/* C_poly_text::CreateText (0x48d280): frame = esp at entry (retaddr, arg1..arg14) */
void on_create(void* frame_)
{
    unsigned char* f = (unsigned char*)frame_;
    const void* text = *(const void* const*)(f + 4);
    float x = *(float*)(f + 0x0c);
    float y = *(float*)(f + 0x10);
    float sz = *(float*)(f + 0x14);
    unsigned int flags = *(unsigned int*)(f + 0x18);
    unsigned char isWide = f[0x1c];

    load_cfg();

    if (g_log && g_logcount < 4000) {
        char line[256], tb[96];
        int i = 0;
        if (isWide && text) {
            const unsigned short* w = (const unsigned short*)text;
            for (; i < 30 && w[i]; i++) {
                unsigned c = w[i];
                tb[i] = (c >= 0x20 && c < 0x7f) ? (char)c : '?';
            }
        } else if (text) {
            const char* a = (const char*)text;
            for (; i < 30 && a[i]; i++) {
                unsigned char c = (unsigned char)a[i];
                tb[i] = (c >= 0x20 && c < 0x7f) ? (char)c : '?';
            }
        }
        tb[i] = 0;
        snprintf(line, sizeof(line), "%c x=%.4f y=%.4f sz=%.4f fl=%08x | %s\n",
                 isWide ? 'W' : 'N', x, y, sz, flags, tb);
        line[sizeof(line) - 1] = 0;
        log_line(line);
        g_logcount++;
    }

    if (g_hook && isWide) {
        if (g_k != 1.0f) *(float*)(f + 0x14) = sz * g_k;
        if (g_ys != 1.0f || g_dy != 0.0f) *(float*)(f + 0x10) = y * g_ys + g_dy;
    }
}

/* C_wide_text::SetPos (0x4908b0): __thiscall, arg1=x, arg2=y at frame+4 / frame+8 */
void on_setpos(void* frame_)
{
    unsigned char* f = (unsigned char*)frame_;
    float y = *(float*)(f + 8);
    load_cfg();
    if (g_log && g_logcount < 4000) {
        char line[160];
        float x = *(float*)(f + 4);
        snprintf(line, sizeof(line), "SP x=%.4f y=%.4f\n", x, y);
        line[sizeof(line) - 1] = 0;
        log_line(line);
        g_logcount++;
    }
    if (g_hook && (g_ys != 1.0f || g_dy != 0.0f))
        *(float*)(f + 8) = y * g_ys + g_dy;
}

/* C_wide_text::GetExtent (0x490950): full replacement.
 *   __thiscall: ecx = this (wide text), 4 float* args (x0, y0, x1, y1).
 *   Original:  *a1 = inner[0x1c]; *a2 = inner[0x20];
 *              *a3 = inner[0x1c] + inner[4]; *a4 = inner[0x20] + inner[8];
 *   We scale y0/height by g_gy (4/3) so the hit-test rect matches the glyph
 *   box as drawn in the mouse's 1440-normalized space. */
void on_getextent(void* frame_)
{
    unsigned char* f = (unsigned char*)frame_;
    /* frame = esp at entry: frame+0=ret, frame+4=arg1..; pushal-saved ECX is at frame-8 */
    unsigned int self = *(unsigned int*)(f - 8);
    float** a1 = (float**)(f + 4);
    float** a2 = (float**)(f + 8);
    float** a3 = (float**)(f + 0xc);
    float** a4 = (float**)(f + 0x10);
    unsigned int inner;
    float x0, y0, w, h, gy;

    load_cfg();
    inner = self ? *(unsigned int*)(self + 8) : 0;
    if (!inner) {
        if (*a1) **a1 = 0.0f;
        if (*a2) **a2 = 0.0f;
        if (*a3) **a3 = 0.0f;
        if (*a4) **a4 = 0.0f;
        return;
    }
    x0 = *(float*)(inner + 0x1c);
    y0 = *(float*)(inner + 0x20);
    w  = *(float*)(inner + 4);
    h  = *(float*)(inner + 8);
    gy = g_hook ? g_gy : 1.0f;
    if (g_log && g_logcount < 4000) {
        char line[200];
        snprintf(line, sizeof(line),
                 "GE self=%08x inner=%08x pos=(%.4f,%.4f) box=(%.4f,%.4f,%.4f,%.4f) gy=%.4f\n",
                 self, inner, *(float*)(inner + 0x14), *(float*)(inner + 0x18),
                 x0, y0, x0 + w, y0 + h, gy);
        line[sizeof(line) - 1] = 0;
        log_line(line);
        g_logcount++;
    }
    if (*a1) **a1 = x0;
    if (*a2) **a2 = y0 * gy;
    if (*a3) **a3 = x0 + w;
    if (*a4) **a4 = (y0 + h) * gy;
}

typedef HFONT (WINAPI *CreateFontA_t)(int,int,int,int,int,DWORD,DWORD,DWORD,DWORD,DWORD,DWORD,DWORD,DWORD,LPCSTR);
static CreateFontA_t g_realCF;
static HFONT WINAPI my_CreateFontA(int h,int w,int esc,int ori,int weight,DWORD it,DWORD ul,DWORD so,DWORD cs,DWORD op,DWORD cp,DWORD q,DWORD pf,LPCSTR face)
{
    {
        static int cfcount = 0;
        if (g_log && cfcount < 500) {
            char line[200];
            snprintf(line, sizeof(line), "CF h=%d w=%d wt=%d cs=%d pf=%d face=%s\n", h, w, weight, (int)cs, (int)pf, face ? face : "(null)");
            line[sizeof(line)-1]=0; log_line(line); cfcount++;
        }
    }
    load_cfg();
    if (g_font[0] && face && strcmp(face, "MS Gothic") == 0) {
        face = g_font;
        cs = (DWORD)g_fcharset;
    }
    return g_realCF(h,w,esc,ori,weight,it,ul,so,cs,op,cp,q,pf,face);
}

typedef BOOL (WINAPI *TextOutW_t)(HDC,int,int,LPCWSTR,int);
static TextOutW_t g_realTOW;
static BOOL WINAPI my_TextOutW(HDC hdc,int x,int y,LPCWSTR str,int cnt)
{
    {
        static int tocount = 0;
        if (g_log && tocount < 200) {
            char line[300]; WCHAR wf[64]; char af[64]; int i;
            {
                typedef int (WINAPI *GetTextFaceW_t)(HDC,int,LPWSTR);
                static GetTextFaceW_t gtf;
                if (!gtf) gtf = (GetTextFaceW_t)GetProcAddress(GetModuleHandleA("gdi32.dll"), "GetTextFaceW");
                wf[0]=0; if (gtf) gtf(hdc, 64, wf);
            }
            for (i=0;i<63 && wf[i];i++) af[i]=(wf[i]<0x80)?(char)wf[i]:'?';
            af[i]=0;
            snprintf(line, sizeof(line), "TOW face=%s cnt=%d text=", af, cnt);
            {
                int p=(int)strlen(line);
                for (i=0;i<cnt && i<6 && p<250;i++) { unsigned c = (unsigned)(unsigned short)str[i]; p += snprintf(line+p, sizeof(line)-p, "%04x ", c); }
            }
            strcat(line, "\n");
            log_line(line); tocount++;
        }
    }
    return g_realTOW(hdc,x,y,str,cnt);
}

static int patch_site(unsigned char* base, unsigned int va, int len,
                      const unsigned char* expect, void* detour_fn, void** tramp_out)
{
    unsigned char* ct = base + (va - BASE_ADDR);
    unsigned char* tramp;
    DWORD oldp;
    int i;
    for (i = 0; i < len; i++) if (ct[i] != expect[i]) return 0;
    if (tramp_out) {
        tramp = (unsigned char*)VirtualAlloc(NULL, 64, MEM_COMMIT | MEM_RESERVE, PAGE_EXECUTE_READWRITE);
        if (!tramp) return 0;
        memcpy(tramp, ct, len);
        tramp[len] = 0xE9;
        *(int*)(tramp + len + 1) = (int)((ct + len) - (tramp + len + 5));
        *tramp_out = tramp;
    }
    if (!VirtualProtect(ct, len, PAGE_EXECUTE_READWRITE, &oldp)) return 0;
    ct[0] = 0xE9;
    *(int*)(ct + 1) = (int)((unsigned char*)detour_fn - (ct + 5));
    for (i = 5; i < len; i++) ct[i] = 0x90;
    VirtualProtect(ct, len, oldp, &oldp);
    FlushInstructionCache(GetCurrentProcess(), ct, len);
    return 1;
}

static void install_hook(void)
{
    HMODULE hm = GetModuleHandleA("hde.exe");
    unsigned char* base;
    static const unsigned char exp_ct[7] = {0x83,0xEC,0x50,0x8A,0x44,0x24,0x6C};
    static const unsigned char exp_sp[8] = {0x56,0x8B,0x71,0x08,0x8B,0x44,0x24,0x08};
    static const unsigned char exp_ge[7] = {0x8B,0x41,0x08,0x8B,0x4C,0x24,0x04};
    extern void detour(void);
    extern void detour_sp(void);
    extern void detour_ge(void);
    if (!hm) return;
    base = (unsigned char*)hm;
    patch_site(base, CREATETEXT_VA, CREATETEXT_LEN, exp_ct, (void*)&detour, &g_tramp);
    {
        unsigned char* slot = base + (IAT_CREATEFONTA - BASE_ADDR);
        DWORD oldp;
        g_realCF = *(CreateFontA_t*)slot;
        if (g_realCF && VirtualProtect(slot, 4, PAGE_EXECUTE_READWRITE, &oldp)) {
            *(void**)slot = (void*)&my_CreateFontA;
            VirtualProtect(slot, 4, oldp, &oldp);
            FlushInstructionCache(GetCurrentProcess(), slot, 4);
        }
        {
            unsigned char* slot2 = base + (IAT_TEXTOUTW - BASE_ADDR);
            g_realTOW = *(TextOutW_t*)slot2;
            if (g_realTOW && VirtualProtect(slot2, 4, PAGE_EXECUTE_READWRITE, &oldp)) {
                *(void**)slot2 = (void*)&my_TextOutW;
                VirtualProtect(slot2, 4, oldp, &oldp);
                FlushInstructionCache(GetCurrentProcess(), slot2, 4);
            }
        }
    }
    patch_site(base, WIDESETPOS_VA, WIDESETPOS_LEN, exp_sp, (void*)&detour_sp, &g_tramp_sp);
    /* full replacement: no trampoline */
    patch_site(base, WIDEGETEXT_VA, WIDEGETEXT_LEN, exp_ge, (void*)&detour_ge, NULL);
}

BOOL WINAPI DllMain(HINSTANCE hinst, DWORD reason, LPVOID reserved)
{
    (void)reserved;
    if (reason == DLL_PROCESS_ATTACH) {
        DisableThreadLibraryCalls(hinst);
        install_hook();
    }
    return TRUE;
}
