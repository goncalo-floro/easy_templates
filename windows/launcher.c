/* Abre o Easy Templates com o Python que vem na pasta, sem janela de terminal. */
#include <windows.h>
#include <wchar.h>

#define SIZE 4096

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR args, int show) {
    static wchar_t folder[SIZE], python[SIZE], command[3 * SIZE];
    STARTUPINFOW startup = { .cb = sizeof startup };
    PROCESS_INFORMATION process;

    DWORD length = GetModuleFileNameW(NULL, folder, SIZE);
    wchar_t *slash = length && length < SIZE ? wcsrchr(folder, L'\\') : NULL;
    if (slash) *slash = 0;
    swprintf(python, SIZE, L"%ls\\python\\pythonw.exe", folder);
    swprintf(command, 3 * SIZE, L"\"%ls\" -I -X utf8 \"%ls\\app\\iniciar.py\" --app", python, folder);

    if (!slash || !CreateProcessW(python, command, NULL, NULL, FALSE, 0, NULL, folder, &startup, &process)) {
        MessageBoxW(NULL, L"N\u00e3o encontrei os ficheiros da aplica\u00e7\u00e3o.\n\n"
                          L"Extrai o zip completo para uma pasta e abre o Easy Templates.exe a partir de l\u00e1.",
                    L"Easy Templates", MB_ICONERROR);
        return 1;
    }
    CloseHandle(process.hThread);
    CloseHandle(process.hProcess);
    return 0;
}
