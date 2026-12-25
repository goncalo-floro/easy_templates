/* Easy Templates.exe: corre a aplicação dentro deste processo, com o Python que vem na pasta. */
#include <windows.h>
#include <wchar.h>

#define SIZE 4096
#define PYTHON L"python312.dll"

typedef void (*SetHome)(const wchar_t *);
typedef int (*Main)(int, wchar_t **);

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show) {
    static wchar_t exe[SIZE], folder[SIZE], home[SIZE], dll[SIZE], script[SIZE];
    HMODULE python = NULL;
    SetHome set_home = NULL;
    Main run = NULL;

    DWORD length = GetModuleFileNameW(NULL, exe, SIZE);
    if (length && length < SIZE) {
        wcscpy(folder, exe);
        wchar_t *slash = wcsrchr(folder, L'\\');
        if (slash) *slash = 0;
        swprintf(home, SIZE, L"%ls\\python", folder);
        swprintf(dll, SIZE, L"%ls\\" PYTHON, home);
        swprintf(script, SIZE, L"%ls\\app\\iniciar.py", folder);
        python = LoadLibraryExW(dll, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
    }
    if (python) {
        set_home = (SetHome)(void *)GetProcAddress(python, "Py_SetPythonHome");
        run = (Main)(void *)GetProcAddress(python, "Py_Main");
    }
    if (!run || !set_home || GetFileAttributesW(script) == INVALID_FILE_ATTRIBUTES) {
        MessageBoxW(NULL, L"N\u00e3o encontrei os ficheiros da aplica\u00e7\u00e3o.\n\n"
                          L"Extrai o zip completo para uma pasta e abre o Easy Templates.exe a partir de l\u00e1.\n\n"
                          L"The application files are missing. Extract the whole zip to a folder and open it from there.",
                    L"Easy Templates", MB_ICONERROR);
        return 1;
    }
    wchar_t *command[] = { exe, L"-I", L"-X", L"utf8", script, NULL };
    set_home(home);
    return run(5, command);
}
