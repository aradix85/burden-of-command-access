/* start.exe                      the game with the layer
   start.exe <script> [arguments]  that script under the game's Python, through boot.py
   start.exe --where               print the folder the game is in

   Burden of Command bundles its own Python as python3NN.dll in the game folder, without a
   python.exe. This is that missing program. It asks Steam where the game is, finds the DLL there
   by name, whatever its version, and runs ..\boot.py under it; boot.py runs the script, and with
   no script ..\launch.py. Beside itself it writes start._pth, from which that Python takes its
   search path and nothing else. What goes wrong it says through NVDA, in one sentence.

   Build, from a prompt where vcvars64.bat has set up the C compiler:

       cl /nologo /O1 /MT /W4 start.c /Fe:start.exe advapi32.lib

   /MT: the C runtime is linked in, so the program needs nothing installed beside it.
*/
#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>
#include <wctype.h>

#define STEAM_APP L"887490"
#define ROOM 1024

typedef int (*py_main)(int, wchar_t **);

/* A small text file, UTF-8 on disk, as wide text; NULL when it cannot be read. */
static wchar_t *read_text(const wchar_t *path)
{
    HANDLE file = CreateFileW(path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE, NULL,
                              OPEN_EXISTING, 0, NULL);
    DWORD size, got = 0;
    char *bytes;
    wchar_t *text;
    int n;

    if (file == INVALID_HANDLE_VALUE)
        return NULL;
    size = GetFileSize(file, NULL);
    bytes = malloc(size + 1);
    ReadFile(file, bytes, size, &got, NULL);
    CloseHandle(file);
    n = MultiByteToWideChar(CP_UTF8, 0, bytes, (int)got, NULL, 0);
    text = malloc((n + 1) * sizeof(wchar_t));
    MultiByteToWideChar(CP_UTF8, 0, bytes, (int)got, text, n);
    text[n] = 0;
    free(bytes);
    return text;
}

/* The value after a quoted key in Valve's text format: the next quoted string, with \\ read as \.
   Returns where to read on, or NULL when the key is not there. */
static const wchar_t *value_after(const wchar_t *text, const wchar_t *key, wchar_t *out)
{
    const wchar_t *p = wcsstr(text, key);
    size_t n = 0;

    if (p == NULL)
        return NULL;
    p = wcschr(p + wcslen(key), L'"');
    if (p == NULL)
        return NULL;
    for (p++; *p && *p != L'"' && n + 1 < ROOM; p++) {
        if (*p == L'\\' && p[1] == L'\\')
            p++;
        out[n++] = *p;
    }
    out[n] = 0;
    return p;
}

/* Where Steam installed the game: Steam's own folder from the registry, its list of libraries,
   and in the library that holds the game's manifest the folder that manifest names. */
static int find_game(wchar_t *game)
{
    static wchar_t steam[ROOM], library[ROOM], path[ROOM], folder[ROOM];
    DWORD size = sizeof steam;
    const wchar_t *at;
    wchar_t *manifest;

    if (RegGetValueW(HKEY_CURRENT_USER, L"Software\\Valve\\Steam", L"SteamPath", RRF_RT_REG_SZ,
                     NULL, steam, &size) != ERROR_SUCCESS)
        return 0;
    swprintf(path, ROOM, L"%ls\\steamapps\\libraryfolders.vdf", steam);
    at = read_text(path);
    while (at != NULL && (at = value_after(at, L"\"path\"", library)) != NULL) {
        swprintf(path, ROOM, L"%ls\\steamapps\\appmanifest_" STEAM_APP L".acf", library);
        manifest = read_text(path);
        if (manifest != NULL && value_after(manifest, L"\"installdir\"", folder) != NULL) {
            swprintf(game, ROOM, L"%ls\\steamapps\\common\\%ls", library, folder);
            return 1;
        }
    }
    return 0;
}

/* The interpreter the game bundles: the DLL named python3 plus digits. */
static py_main find_python(const wchar_t *game)
{
    static wchar_t path[ROOM];
    WIN32_FIND_DATAW found;
    HANDLE search;
    HMODULE python = NULL;

    swprintf(path, ROOM, L"%ls\\python3*.dll", game);
    search = FindFirstFileW(path, &found);
    if (search == INVALID_HANDLE_VALUE)
        return NULL;
    do {
        const wchar_t *p = found.cFileName + 7;  /* past "python3" */
        if (!iswdigit(*p))
            continue;  /* python3.dll and python3t.dll are not the interpreter */
        while (iswdigit(*p))
            p++;
        if (_wcsicmp(p, L".dll") != 0)
            continue;
        swprintf(path, ROOM, L"%ls\\%ls", game, found.cFileName);
        python = LoadLibraryExW(path, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
    } while (python == NULL && FindNextFileW(search, &found));
    FindClose(search);
    return python == NULL ? NULL : (py_main)GetProcAddress(python, "Py_Main");
}

/* Text as UTF-8 into a file handle. */
static void put(HANDLE file, const wchar_t *text)
{
    static char bytes[4 * ROOM];
    DWORD done;
    int n = WideCharToMultiByte(CP_UTF8, 0, text, -1, bytes, sizeof bytes, NULL, NULL);

    WriteFile(file, bytes, (DWORD)(n - 1), &done, NULL);
}

static wchar_t mod[ROOM];  /* the folder above this program's: boot.py, launch.py, nvda\ */

/* The exit for a failure, shaped like speech.failure in ..\speech.py: one sentence with where,
   what and what to do now, to stderr first and then to NVDA, speech and braille alike. A player
   who starts this from the Explorer never sees the console. Without the client it stays silent. */
static int fail(const wchar_t *where, const wchar_t *what, const wchar_t *remedy)
{
    static wchar_t sentence[2 * ROOM], client[ROOM];
    typedef unsigned long (*nvda_text)(const wchar_t *);
    typedef unsigned long (*nvda_plain)(void);
    HMODULE nvda;

    swprintf(sentence, 2 * ROOM, L"%ls: %ls, %ls", where, what, remedy);
    fwprintf(stderr, L"%ls\n", sentence);
    swprintf(client, ROOM, L"%ls\\nvda\\nvdaControllerClient.dll", mod);
    nvda = LoadLibraryW(client);
    if (nvda != NULL) {
        ((nvda_plain)GetProcAddress(nvda, "nvdaController_cancelSpeech"))();
        ((nvda_text)GetProcAddress(nvda, "nvdaController_speakText"))(sentence);
        ((nvda_text)GetProcAddress(nvda, "nvdaController_brailleMessage"))(sentence);
    }
    return 2;
}

int wmain(int argc, wchar_t **argv)
{
    static const wchar_t STARTING[] = L"Starting Burden of Command";
    static wchar_t game[ROOM], mine[ROOM], line[2 * ROOM], boot[ROOM], launch[ROOM];
    wchar_t **arguments;
    HANDLE file;
    py_main run;
    int i, n = 0, status;

    GetModuleFileNameW(NULL, mine, ROOM);
    wcscpy_s(mod, ROOM, mine);
    *wcsrchr(mod, L'\\') = 0;        /* ...\mod\start */
    *wcsrchr(mod, L'\\') = 0;        /* ...\mod */
    swprintf(boot, ROOM, L"%ls\\boot.py", mod);
    swprintf(launch, ROOM, L"%ls\\launch.py", mod);

    if (!find_game(game))
        return fail(STARTING, L"the game was not found through Steam",
                    L"install it there and start again");
    if (argc == 2 && wcscmp(argv[1], L"--where") == 0) {
        put(GetStdHandle(STD_OUTPUT_HANDLE), game);
        return 0;
    }

    wcscpy_s(wcsrchr(mine, L'.'), 6, L"._pth");
    file = CreateFileW(mine, GENERIC_WRITE, FILE_SHARE_READ, NULL, CREATE_ALWAYS, 0, NULL);
    if (file == INVALID_HANDLE_VALUE)
        return fail(STARTING, L"the layer cannot write in its own folder",
                    L"move it to a folder you may write in and start again");
    swprintf(line, 2 * ROOM, L"%ls\\base_library.zip\n%ls\n", game, game);
    put(file, line);
    CloseHandle(file);

    run = find_python(game);
    if (run == NULL)
        return fail(STARTING, L"the game's own Python could not be loaded",
                    L"let Steam verify the game files and start again");
    arguments = malloc((argc + 4) * sizeof *arguments);
    arguments[n++] = argv[0];
    arguments[n++] = L"-u";
    arguments[n++] = boot;
    if (argc == 1)
        arguments[n++] = launch;
    for (i = 1; i < argc; i++)
        arguments[n++] = argv[i];
    arguments[n] = NULL;
    status = run(n, arguments);
    /* Only for the player's own start: a tool that ends on status 1 is saying something else. */
    if (status != 0 && argc == 1)
        fail(L"Burden of Command", L"the game stopped on an error",
             L"start again, and if it happens again the layer may need an update");
    return status;
}
